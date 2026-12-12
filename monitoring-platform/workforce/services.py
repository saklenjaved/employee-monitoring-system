"""Departments, teams, employees and managers.

Every function takes the logged-in user (`viewer` or `actor`). The organization
always comes from that user on the server, never from request data.
"""
from django.db import transaction
from django.db.models import Count, Exists, IntegerField, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce

from accounts.models import Membership, MembershipStatus, Role, User
from accounts.services import (
    OPEN_STATUSES,
    change_role,
    open_invitation,
    open_membership_in,
    pending_membership,
    send_activation_code,
    set_user_active,
)
from audit.services import record_event
from productivity.services import delete_team_rules

from .models import Department, EmployeeProfile, Team, UserTeam

PERSON_ROLES = (Role.EMPLOYEE, Role.MANAGER)


# --- What a user may see ----------------------------------------------------------------


def departments_for(viewer):
    if viewer.role != Role.ADMIN:
        return Department.objects.none()
    return Department.objects.filter(organization=viewer.organization)


def teams_for(viewer):
    if viewer.role != Role.ADMIN:
        return Team.objects.none()
    return Team.objects.filter(organization=viewer.organization).select_related("department")


def get_department(viewer, pk):
    return departments_for(viewer).filter(pk=pk).first()


def _current_profiles():
    """Employee records of people who still belong. Records of removed people are history, not counted."""
    still_member = Membership.objects.filter(
        user=OuterRef("user"), organization=OuterRef("organization"), status__in=OPEN_STATUSES
    )
    return EmployeeProfile.objects.filter(Exists(still_member))


def _count_for_department(model_rows):
    rows = model_rows.filter(department=OuterRef("pk"), organization=OuterRef("organization"))
    counted = rows.order_by().values("department").annotate(total=Count("pk")).values("total")
    return Coalesce(Subquery(counted, output_field=IntegerField()), 0)


def departments_with_counts(viewer):
    return departments_for(viewer).annotate(
        people_count=_count_for_department(_current_profiles()), team_count=_count_for_department(Team.objects)
    )


def teams_with_counts(viewer):
    return teams_for(viewer).annotate(
        manager_count=Count("memberships", filter=Q(memberships__user__role=Role.MANAGER)),
        employee_count=Count("memberships", filter=Q(memberships__user__role=Role.EMPLOYEE)),
    )


def team_usage(team):
    """What deleting the team affects."""
    from productivity.services import team_rule_count
    from screenshots.services import team_is_excluded  # local import: screenshots imports workforce

    return {
        "members": team.memberships.count(),
        "rule_count": team_rule_count(team),
        "excluded": team_is_excluded(team),
    }


def people_for(viewer):
    """Employees and Managers that an Admin manages. Other roles get nothing."""
    if viewer.role != Role.ADMIN:
        return User.objects.none()
    organization = viewer.organization
    # Memberships and employee records are looked up in this organization only, so a person's
    # history in another organization never shows here.
    memberships = Membership.objects.filter(user=OuterRef("pk"), organization=organization)
    record = EmployeeProfile.objects.filter(user=OuterRef("pk"), organization=organization)
    return User.objects.filter(organization=organization, role__in=PERSON_ROLES).annotate(
        is_member=Exists(memberships.filter(status__in=OPEN_STATUSES)),
        has_pending_invite=Exists(memberships.filter(status=MembershipStatus.PENDING).exclude(role="")),
        awaiting_role=Exists(memberships.filter(status=MembershipStatus.PENDING, role="")),
        employee_code=Subquery(record.values("employee_code")[:1]),
        department_id=Subquery(record.values("department_id")[:1]),
        department_name=Subquery(record.values("department__name")[:1]),
    )


def get_team(viewer, pk):
    return teams_for(viewer).filter(pk=pk).first()


def visible_teams(viewer):
    """Teams whose data `viewer` may see: all teams of the organization for an Admin,
    the teams they belong to for a Manager, none for anyone else."""
    teams = Team.objects.select_related("department")
    if viewer.role == Role.ADMIN:
        return teams.filter(organization=viewer.organization)
    if viewer.role == Role.MANAGER:
        member_of = UserTeam.objects.filter(user=viewer, organization=viewer.organization).values("team_id")
        return teams.filter(organization=viewer.organization, pk__in=member_of)
    return teams.none()


def get_person(viewer, pk):
    return people_for(viewer).filter(pk=pk).first()


def visible_employees(viewer):
    """Employees whose monitoring data `viewer` may see.

    Admin: the whole organization. Manager: employees in the teams they manage.
    Employee: only themselves. Super Admin: nobody (default, to confirm).
    """
    employees = User.objects.filter(role=Role.EMPLOYEE)
    if viewer.role == Role.ADMIN:
        return employees.filter(organization=viewer.organization)
    if viewer.role == Role.MANAGER:
        team_ids = UserTeam.objects.filter(user=viewer, organization=viewer.organization).values("team_id")
        return employees.filter(
            organization=viewer.organization, team_memberships__team_id__in=team_ids
        ).distinct()
    if viewer.role == Role.EMPLOYEE:
        return employees.filter(pk=viewer.pk)
    return employees.none()


# --- Changes ----------------------------------------------------------------------------


def _same_organization(organization, *objects):
    for obj in objects:
        if obj is not None and obj.organization_id != organization.id:
            raise ValueError("Object belongs to a different organization.")


def _set_members(team, managers, employees):
    """Make the team's members exactly these users. Returns (added_ids, removed_ids).

    Call it inside a transaction. A ValueError means nothing was changed.
    """
    managers, employees = list(managers), list(employees)
    for user in managers:
        if user.organization_id != team.organization_id or user.role != Role.MANAGER:
            raise ValueError("Managers must be Manager accounts of this organization.")
    for user in employees:
        if user.organization_id != team.organization_id or user.role != Role.EMPLOYEE:
            raise ValueError("Employees must be Employee accounts of this organization.")

    wanted = {user.pk for user in managers + employees}
    current = set(team.memberships.values_list("user_id", flat=True))
    removed, added = current - wanted, wanted - current
    team.memberships.filter(user_id__in=removed).delete()
    for user_id in added:
        UserTeam.objects.create(organization=team.organization, team=team, user_id=user_id)
    return sorted(added), sorted(removed)


def _member_note(added, removed):
    """A short audit note with user IDs only. Who sees which employees depends on team membership."""
    return f"added: {','.join(map(str, added)) or '-'}; removed: {','.join(map(str, removed)) or '-'}"[:300]


def create_department(actor, organization, name):
    with transaction.atomic():
        department = Department.objects.create(organization=organization, name=name)
        record_event(actor, "department.created", organization=organization, target=department)
    return department


def rename_department(actor, department, name):
    with transaction.atomic():
        department.name = name
        department.save(update_fields=["name"])
        record_event(actor, "department.updated", organization=department.organization, target=department)


def department_usage(department):
    """(people, teams) that belong to the department now."""
    organization = department.organization
    people = _current_profiles().filter(organization=organization, department=department).count()
    return people, Team.objects.filter(organization=organization, department=department).count()


def delete_department(actor, department, move_to=None):
    """Delete a department. Its people and teams move to `move_to`, or are left without a department."""
    organization = department.organization
    _same_organization(organization, move_to)
    if move_to is not None and move_to.pk == department.pk:
        raise ValueError("Choose a different department.")
    with transaction.atomic():
        people = EmployeeProfile.objects.filter(organization=organization, department=department)
        teams = Team.objects.filter(organization=organization, department=department)
        moved_people, moved_teams = people.update(department=move_to), teams.update(department=move_to)
        destination = move_to.pk if move_to else "-"
        detail = f"moved to department {destination}: {moved_people} people, {moved_teams} teams"
        record_event(actor, "department.deleted", organization=organization, target=department, detail=detail[:300])
        department.delete()


def delete_team(actor, team, move_to=None):
    """Delete a team. Its members move to `move_to`, or are left without it. The team's rules are deleted.

    A team that is excluded from screenshots cannot be deleted: its members would start being captured.
    """
    from screenshots.services import team_is_excluded  # local import: screenshots imports workforce

    organization = team.organization
    _same_organization(organization, move_to)
    if move_to is not None and move_to.pk == team.pk:
        raise ValueError("Choose a different team.")
    with transaction.atomic():
        Team.objects.select_for_update().filter(pk=team.pk).first()  # serialize with a new exclusion
        if team_is_excluded(team):
            raise ValueError("This team is excluded from screenshots. Remove the exclusion first.")
        member_ids = sorted(team.memberships.values_list("user_id", flat=True))
        if move_to is not None:
            already = set(move_to.memberships.values_list("user_id", flat=True))
            added = [user_id for user_id in member_ids if user_id not in already]
            for user_id in added:
                UserTeam.objects.create(organization=organization, team=move_to, user_id=user_id)
            if added:
                record_event(
                    actor, "team.updated", organization=organization, target=move_to, detail=_member_note(added, [])
                )
        delete_team_rules(actor, team)
        destination = move_to.pk if move_to else "-"
        detail = f"moved to team {destination}; {_member_note([], member_ids)}"
        record_event(actor, "team.deleted", organization=organization, target=team, detail=detail[:300])
        team.delete()


def create_team(actor, organization, name, department, managers=(), employees=()):
    """Create a team with its managers and employees in one step."""
    _same_organization(organization, department)
    with transaction.atomic():
        team = Team.objects.create(organization=organization, name=name, department=department)
        added, removed = _set_members(team, managers, employees)
        record_event(
            actor, "team.created", organization=organization, target=team, detail=_member_note(added, removed)
        )
    return team


def update_team(actor, team, name, department, managers, employees):
    """Rename a team and set its department, managers and employees."""
    organization = team.organization
    _same_organization(organization, department)
    with transaction.atomic():
        team.name = name
        team.department = department
        team.save(update_fields=["name", "department"])
        added, removed = _set_members(team, managers, employees)
        record_event(
            actor, "team.updated", organization=organization, target=team, detail=_member_note(added, removed)
        )
    return team


def create_person(actor, organization, email, full_name, role, employee_code, department, request, team=None):
    """Invite an Employee or Manager and email them an activation code. Returns (user, email_sent).

    A person who worked here before gets their old employee record back with the new details.
    Raises ValueError when the invitation is refused (see accounts.services.open_invitation).
    """
    if role not in PERSON_ROLES:
        raise ValueError("Only Employee and Manager accounts are created here.")
    _same_organization(organization, department, team)
    with transaction.atomic():
        user, membership, code = open_invitation(actor, organization, email, full_name, role)
        EmployeeProfile.objects.update_or_create(
            user=user,
            organization=organization,
            defaults={"department": department, "employee_code": employee_code},
        )
        if team is not None:
            _, added = UserTeam.objects.get_or_create(organization=organization, team=team, user=user)
            if added:
                record_event(
                    actor, "team.updated", organization=organization, target=team, detail=_member_note([user.pk], [])
                )
    # Sent after the commit, so a rolled-back invitation never emails a code.
    return user, send_activation_code(request, membership, code)


def update_person(actor, person, full_name, employee_code, department):
    organization = person.organization
    _same_organization(organization, department)
    with transaction.atomic():
        person.full_name = full_name
        person.save(update_fields=["full_name"])
        profile, _ = EmployeeProfile.objects.get_or_create(user=person, organization=organization)
        profile.employee_code = employee_code
        profile.department = department
        profile.save(update_fields=["employee_code", "department"])
        record_event(actor, "employee.updated", organization=organization, target=person)


def set_person_active(actor, person, active):
    """Activate or deactivate an Employee or Manager. An Admin cannot deactivate themselves.

    Returns how many PCs were disconnected. Activating disconnects nothing unless a PC is somehow still connected.
    """
    if person.pk == actor.pk:
        raise ValueError("You cannot change your own status.")
    if open_membership_in(person, actor.organization) is None:
        raise ValueError("This person was removed from the organization. Invite them again to give access back.")
    if pending_membership(person) is not None:
        # Only the activation code opens a pending account. Send a new code instead.
        raise ValueError("This person has not activated the account yet.")
    # local import: devices and workforce import each other
    from devices.services import connected_pc_count, revoke_devices_for

    with transaction.atomic():
        if person.is_active == active:
            return 0  # nothing changes, so nothing is disconnected
        set_user_active(actor, person, active)
        # Deactivating resets the whole setup, so the employee downloads and installs WinAgent again.
        if active and not connected_pc_count(actor.organization, person):
            return 0
        return revoke_devices_for(actor, actor.organization, person)


def change_person_role(actor, person, role):
    """Switch a person between Employee and Manager. Returns (PCs disconnected, teams left).

    Refused while a team of theirs is excluded from screenshots: leaving it would let capture start.

    Team links are removed: a link means "member" for an Employee and "manages" for a Manager, so keeping
    them would silently give or take away access to other people's data. Leaving the Employee role also
    disconnects the PCs.
    """
    from devices.services import revoke_devices_for  # local import: devices and workforce import each other
    from screenshots.services import team_is_excluded  # local import: screenshots imports workforce

    organization = actor.organization
    membership = open_membership_in(person, organization)
    if membership is None:
        raise ValueError("This person was removed from the organization. Invite them again to give access back.")
    if pending_membership(person) is not None:
        raise ValueError("This person has not activated the account yet.")
    if role not in PERSON_ROLES:
        raise ValueError("Choose Employee or Manager.")
    if person.role == role:
        raise ValueError("This person already has that role.")
    with transaction.atomic():
        revoked = revoke_devices_for(actor, organization, person) if person.role == Role.EMPLOYEE else 0
        links = UserTeam.objects.filter(organization=organization, user=person).select_related("team")
        left = [link.team for link in links]
        if any(team_is_excluded(team) for team in left):
            raise ValueError("A team of this person is excluded from screenshots. Remove the exclusion first.")
        for team in left:
            record_event(
                actor, "team.updated", organization=organization, target=team, detail=_member_note([], [person.pk])
            )
        links.delete()
        change_role(actor, membership, role)
        person.role = role
    return revoked, len(left)


def add_to_team(actor, team, person):
    """Add one person to a team. A Manager added this way manages the team."""
    organization = actor.organization
    _same_organization(organization, team, person)
    if person.role not in PERSON_ROLES or not person.is_active:
        raise ValueError("Only an active Employee or Manager can be added to a team.")
    with transaction.atomic():
        _, added = UserTeam.objects.get_or_create(organization=organization, team=team, user=person)
        if added:
            record_event(
                actor, "team.updated", organization=organization, target=team, detail=_member_note([person.pk], [])
            )
