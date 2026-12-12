"""Adversarial tests for A8 (add to a team), A9 (change role) and A11 (device side effects of activation)."""
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts import services as account_services
from accounts.models import Membership, MembershipStatus, Role, User
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog
from devices.models import Device, MonitoringStart, SetupWindow
from devices.tests.test_setup import make_device
from screenshots.models import ScreenshotExclusion
from workforce.models import Team, UserTeam


def make_team(org, name, *users):
    team = Team.objects.create(organization=org, name=name)
    for user in users:
        UserTeam.objects.create(organization=org, team=team, user=user)
    return team


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org)
        cls.other_admin = make_user("admin@b.test", Role.ADMIN, cls.other_org)
        cls.other_emp = make_user("e@b.test", Role.EMPLOYEE, cls.other_org)
        cls.team = make_team(cls.org, "Alpha", cls.manager, cls.emp)
        cls.other_team = make_team(cls.other_org, "Foreign")

    def setUp(self):
        cache.clear()
        self.client.force_login(self.admin)

    def change(self, person, role):
        return self.client.post(reverse("person_change_role", args=[person.pk]), {"role": role}, follow=True)

    def role_of(self, person):
        user = User.objects.get(pk=person.pk)
        return user.role, Membership.objects.get(user=user).role

    def actions(self, action):
        return AuditLog.objects.filter(action=action)

    def invite(self, email, role=Role.EMPLOYEE):
        user, _, _ = account_services.open_invitation(self.admin, self.org, email, "Pending Person", role)
        return user


class ChangeRoleTests(Base):
    def test_employee_made_manager_does_not_become_manager_of_their_old_team(self):
        make_device(self.emp)
        self.change(self.emp, "manager")
        self.assertEqual(self.role_of(self.emp), ("manager", "manager"))
        self.assertFalse(UserTeam.objects.filter(user=self.emp).exists())
        self.assertFalse(Device.objects.filter(user=self.emp, is_active=True).exists())
        entry = self.actions("user.role_changed").get()
        self.assertEqual(
            (entry.actor, entry.organization, entry.target_id), (self.admin, self.org, str(self.emp.pk))
        )
        self.assertEqual(entry.detail, "employee -> manager")
        self.assertEqual(self.actions("device.revoked").count(), 1)
        self.assertEqual(self.actions("team.updated").count(), 1)

    def test_manager_made_employee_does_not_become_a_member_of_the_team_they_managed(self):
        self.change(self.manager, "employee")
        self.assertEqual(self.role_of(self.manager), ("employee", "employee"))
        self.assertFalse(UserTeam.objects.filter(user=self.manager).exists())
        self.assertTrue(UserTeam.objects.filter(user=self.emp, team=self.team).exists())

    def test_role_change_stops_running_monitoring_and_closes_the_setup_window(self):
        device = make_device(self.emp)
        now = timezone.now()
        start = MonitoringStart.objects.create(
            organization=self.org, user=self.emp, device=device, status=MonitoringStart.Status.CONFIRMED,
            expires_at=now, authorized_until=now + timedelta(hours=2),
        )
        window = SetupWindow.objects.create(
            organization=self.org, user=self.emp, expires_at=now + timedelta(minutes=30), install_token_hash="x" * 64
        )
        self.change(self.emp, "manager")
        start.refresh_from_db()
        window.refresh_from_db()
        self.assertEqual(start.status, MonitoringStart.Status.EXPIRED)
        self.assertIsNotNone(window.closed_at)
        self.assertEqual(window.install_token_hash, "")

    def test_leaving_a_screenshot_excluded_team_by_role_change_is_refused_and_nothing_changes(self):
        ScreenshotExclusion.objects.create(organization=self.org, team=self.team)
        make_device(self.emp)
        self.change(self.emp, "manager")
        self.assertEqual(self.role_of(self.emp), ("employee", "employee"))
        self.assertTrue(UserTeam.objects.filter(user=self.emp, team=self.team).exists())
        self.assertTrue(Device.objects.get(user=self.emp).is_active)
        self.assertFalse(self.actions("device.revoked").exists())
        self.assertFalse(self.actions("user.role_changed").exists())

    def test_pending_invitation_cannot_change_role(self):
        pending = self.invite("new@a.test")
        UserTeam.objects.create(organization=self.org, team=self.team, user=pending)
        self.change(pending, "manager")
        self.assertEqual(self.role_of(pending), ("employee", "employee"))
        self.assertTrue(UserTeam.objects.filter(user=pending).exists())
        self.assertFalse(self.actions("user.role_changed").exists())

    def test_person_page_of_a_pending_invitation_offers_no_role_change(self):
        pending = self.invite("new@a.test")
        response = self.client.get(reverse("person_detail", args=[pending.pk]))
        self.assertNotContains(response, reverse("person_change_role", args=[pending.pk]))

    def test_another_organizations_person_is_not_found(self):
        response = self.client.post(reverse("person_change_role", args=[self.other_emp.pk]), {"role": "manager"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.role_of(self.other_emp), ("employee", "employee"))
        self.assertFalse(self.actions("user.role_changed").exists())

    def test_manager_employee_super_admin_and_anonymous_cannot_change_roles(self):
        url = reverse("person_change_role", args=[self.emp.pk])
        for user in (self.manager, self.emp, make_super_admin()):
            self.client.force_login(user)
            self.assertEqual(self.client.post(url, {"role": "manager"}).status_code, 403, user.role)
        self.client.logout()
        self.assertEqual(self.client.post(url, {"role": "manager"}).status_code, 302)
        self.assertEqual(self.role_of(self.emp), ("employee", "employee"))
        self.assertFalse(self.actions("user.role_changed").exists())

    def test_forged_role_values_are_refused_without_side_effects(self):
        make_device(self.emp)
        for role in ("admin", "super_admin", "", "Manager", "x" * 500, "employee"):
            self.change(self.emp, role)
        self.assertEqual(self.role_of(self.emp), ("employee", "employee"))
        self.assertTrue(Device.objects.get(user=self.emp).is_active)
        self.assertTrue(UserTeam.objects.filter(user=self.emp).exists())
        self.assertFalse(self.actions("user.role_changed").exists())
        self.assertFalse(self.actions("device.revoked").exists())

    def test_an_admin_account_cannot_be_demoted_through_this_page(self):
        second = make_user("admin2@a.test", Role.ADMIN, self.org)
        response = self.client.post(reverse("person_change_role", args=[second.pk]), {"role": "employee"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.role_of(second), ("admin", "admin"))

    def test_get_does_not_change_a_role(self):
        response = self.client.get(reverse("person_change_role", args=[self.emp.pk]), {"role": "manager"})
        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.role_of(self.emp), ("employee", "employee"))

    def test_posting_the_same_change_twice_writes_one_audit_entry(self):
        self.change(self.emp, "manager")
        self.change(self.emp, "manager")
        self.assertEqual(self.actions("user.role_changed").count(), 1)

    def test_a_failed_audit_write_leaves_role_teams_and_pc_unchanged(self):
        make_device(self.emp)
        with patch("accounts.services.record_event", side_effect=RuntimeError("db down")):
            with self.assertRaises(RuntimeError):
                self.change(self.emp, "manager")
        self.assertEqual(self.role_of(self.emp), ("employee", "employee"))
        self.assertTrue(Device.objects.get(user=self.emp).is_active)
        self.assertTrue(UserTeam.objects.filter(user=self.emp, team=self.team).exists())
        self.assertFalse(self.actions("device.revoked").exists())

    def test_admin_dashboard_and_audit_log_still_load_after_a_role_change(self):
        self.change(self.emp, "manager")
        self.assertContains(self.client.get(reverse("dashboard_organization")), "changed the role of")
        self.assertEqual(self.client.get(reverse("audit_log_list")).status_code, 200)


class AddToTeamTests(Base):
    def add(self, person, value):
        return self.client.post(reverse("person_add_team", args=[person.pk]), {"team": value}, follow=True)

    def setUp(self):
        super().setUp()
        self.second = make_team(self.org, "Beta")

    def test_adding_a_person_writes_one_audit_entry_even_when_posted_twice(self):
        self.add(self.emp, self.second.pk)
        self.add(self.emp, self.second.pk)
        self.assertEqual(UserTeam.objects.filter(user=self.emp, team=self.second).count(), 1)
        self.assertEqual(self.actions("team.updated").count(), 1)

    def test_another_organizations_team_is_refused(self):
        self.add(self.emp, self.other_team.pk)
        self.assertFalse(UserTeam.objects.filter(team=self.other_team).exists())
        self.assertFalse(self.actions("team.updated").exists())

    def test_another_organizations_person_is_not_found(self):
        response = self.add(self.other_emp, self.second.pk)
        self.assertEqual(response.status_code, 404)
        self.assertFalse(UserTeam.objects.filter(user=self.other_emp).exists())

    def test_manager_cannot_add_people_to_teams(self):
        self.client.force_login(self.manager)
        response = self.add(self.manager, self.second.pk)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(UserTeam.objects.filter(team=self.second).exists())

    def test_deactivated_and_pending_people_are_not_added(self):
        User.objects.filter(pk=self.emp.pk).update(is_active=False)
        pending = self.invite("new@a.test", Role.MANAGER)
        self.add(self.emp, self.second.pk)
        self.add(pending, self.second.pk)
        self.assertFalse(UserTeam.objects.filter(team=self.second).exists())

    def test_junk_team_values_show_a_message_instead_of_crashing(self):
        for value in ("", "abc", "-1", "1.5", "²", "9" * 30):
            with self.subTest(value=value):
                response = self.add(self.emp, value)
                self.assertEqual(response.status_code, 200)
        self.assertFalse(UserTeam.objects.filter(team=self.second).exists())

    def person_form(self, team):
        return {"email": "fresh@a.test", "full_name": "Fresh", "role": "manager", "employee_code": "", "team": team}

    def test_new_person_with_another_organizations_team_creates_nobody(self):
        response = self.client.post(reverse("person_create"), self.person_form(self.other_team.pk))
        self.assertIn("team", response.context["form"].errors)
        self.assertFalse(User.objects.filter(email="fresh@a.test").exists())
        self.assertFalse(UserTeam.objects.filter(team=self.other_team).exists())

    def test_new_person_form_offers_the_team_field_and_saves_the_link(self):
        self.assertContains(self.client.get(reverse("person_create")), 'name="team"')
        self.client.post(reverse("person_create"), self.person_form(self.second.pk))
        user = User.objects.get(email="fresh@a.test")
        self.assertEqual(list(UserTeam.objects.filter(user=user).values_list("team_id", flat=True)), [self.second.pk])
        self.assertEqual(self.actions("team.updated").get().target_id, str(self.second.pk))


class ActivationSideEffectTests(Base):
    def set_active(self, value, person=None):
        person = person or self.emp
        return self.client.post(reverse("person_set_active", args=[person.pk]), {"active": value}, follow=True)

    def test_activating_with_no_pc_does_not_reset_the_setup(self):
        User.objects.filter(pk=self.emp.pk).update(is_active=False)
        window = SetupWindow.objects.create(
            organization=self.org, user=self.emp, expires_at=timezone.now() + timedelta(minutes=30),
            install_token_hash="x" * 64,
        )
        self.set_active("1")
        window.refresh_from_db()
        self.assertTrue(User.objects.get(pk=self.emp.pk).is_active)
        self.assertEqual((window.closed_at, window.install_token_hash), (None, "x" * 64))
        self.assertFalse(self.actions("device.revoked").exists())

    def test_activating_an_already_active_person_does_not_disconnect_their_pc(self):
        """A re-posted or stale Activate form: there is nothing to activate, so nothing may be revoked."""
        device = make_device(self.emp)
        self.set_active("1")
        device.refresh_from_db()
        self.assertTrue(device.is_active)
        self.assertFalse(self.actions("device.revoked").exists())

    def test_person_page_and_result_message_say_how_many_pcs_are_disconnected(self):
        make_device(self.emp)
        make_device(self.emp)
        make_device(self.emp, active=False)
        page = self.client.get(reverse("person_detail", args=[self.emp.pk]))
        self.assertContains(page, "Deactivating disconnects 2 PCs.")
        response = self.set_active("0")
        self.assertContains(response, "deactivated. 2 PCs disconnected.")

    def test_no_device_warning_when_no_pc_is_connected(self):
        page = self.client.get(reverse("person_detail", args=[self.emp.pk]))
        self.assertNotContains(page, "disconnects")
        self.assertNotContains(self.set_active("0"), "disconnected")

    def test_membership_stays_active_after_deactivate_and_activate(self):
        self.set_active("0")
        self.set_active("1")
        self.assertEqual(Membership.objects.get(user=self.emp).status, MembershipStatus.ACTIVE)
