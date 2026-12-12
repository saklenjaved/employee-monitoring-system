"""Adversarial tests for A10: rename and delete departments and teams."""
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog
from productivity.models import ClassificationRule
from screenshots.models import ScreenshotExclusion
from workforce.models import Department, EmployeeProfile, Team, UserTeam


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org)
        cls.emp2 = make_user("e2@a.test", Role.EMPLOYEE, cls.org)

        cls.dept = Department.objects.create(organization=cls.org, name="Sales")
        cls.dept2 = Department.objects.create(organization=cls.org, name="Ops")
        cls.foreign_dept = Department.objects.create(organization=cls.other_org, name="Foreign dept")

        cls.team = Team.objects.create(organization=cls.org, name="Alpha", department=cls.dept)
        cls.team2 = Team.objects.create(organization=cls.org, name="Beta")
        cls.foreign_team = Team.objects.create(organization=cls.other_org, name="Foreign team")
        for user in (cls.manager, cls.emp, cls.emp2):
            UserTeam.objects.create(organization=cls.org, team=cls.team, user=user)
        UserTeam.objects.create(organization=cls.org, team=cls.team2, user=cls.emp2)
        EmployeeProfile.objects.create(organization=cls.org, user=cls.emp, department=cls.dept)

    def setUp(self):
        cache.clear()
        self.client.force_login(self.admin)

    def members(self, team):
        return set(UserTeam.objects.filter(team=team).values_list("user_id", flat=True))

    def rule(self, pattern, team=None, org=None):
        return ClassificationRule.objects.create(
            organization=org or self.org, item_type="app", pattern=pattern, category="neutral", team=team
        )

    def delete_team(self, team=None, move_to=""):
        return self.client.post(reverse("team_delete", args=[(team or self.team).pk]), {"move_to": move_to})

    def delete_dept(self, dept=None, move_to=""):
        return self.client.post(reverse("department_delete", args=[(dept or self.dept).pk]), {"move_to": move_to})

    def assert_untouched(self):
        self.assertTrue(Team.objects.filter(pk=self.team.pk, department=self.dept).exists())
        self.assertTrue(Department.objects.filter(pk=self.dept.pk).exists())
        self.assertEqual(self.members(self.team), {self.manager.pk, self.emp.pk, self.emp2.pk})
        self.assertFalse(
            AuditLog.objects.filter(action__in=["team.deleted", "department.deleted", "team.updated"]).exists()
        )


class DeleteTeamTests(Base):
    def test_moving_members_keeps_each_once_and_leaves_no_old_links(self):
        self.delete_team(move_to=self.team2.pk)
        self.assertFalse(Team.objects.filter(pk=self.team.pk).exists())
        self.assertEqual(self.members(self.team2), {self.manager.pk, self.emp.pk, self.emp2.pk})
        self.assertEqual(UserTeam.objects.filter(user=self.emp2).count(), 1)
        entry = AuditLog.objects.get(action="team.deleted")
        self.assertEqual((entry.actor, entry.organization), (self.admin, self.org))
        self.assertEqual(entry.target_id, str(self.team.pk))

    def test_deleting_without_a_destination_removes_links_but_no_person(self):
        self.delete_team()
        self.assertFalse(UserTeam.objects.filter(user__in=[self.manager, self.emp]).exists())
        self.assertEqual(User.objects.filter(organization=self.org).count(), 4)

    def test_team_rules_are_deleted_with_one_audit_entry_each_and_other_rules_stay(self):
        self.rule("a.exe", self.team)
        self.rule("b.exe", self.team)
        other = self.rule("c.exe", self.team2)
        wide = self.rule("d.exe")
        self.delete_team()
        self.assertEqual(set(ClassificationRule.objects.values_list("pk", flat=True)), {other.pk, wide.pk})
        self.assertEqual(AuditLog.objects.filter(action="classification_rule.deleted").count(), 2)

    def test_a_team_excluded_from_screenshots_cannot_be_deleted(self):
        ScreenshotExclusion.objects.create(organization=self.org, team=self.team)
        self.rule("a.exe", self.team)
        self.delete_team(move_to=self.team2.pk)
        self.assert_untouched()
        self.assertTrue(ScreenshotExclusion.objects.filter(team=self.team).exists())
        self.assertEqual(ClassificationRule.objects.count(), 1)
        self.assertEqual(self.members(self.team2), {self.emp2.pk})
        page = self.client.get(reverse("team_delete", args=[self.team.pk]))
        self.assertNotContains(page, "Delete team</button>")

    def test_another_organizations_destination_is_refused(self):
        self.delete_team(move_to=self.foreign_team.pk)
        self.assert_untouched()
        self.assertEqual(self.members(self.foreign_team), set())

    def test_the_team_itself_and_junk_destinations_are_refused(self):
        for value in (self.team.pk, "abc", "-1", "999999", "²", "9" * 30):
            with self.subTest(value=value):
                self.assertEqual(self.delete_team(move_to=value).status_code, 200)
        self.assert_untouched()

    def test_another_organizations_team_is_not_found(self):
        for method in (self.client.get, self.client.post):
            response = method(reverse("team_delete", args=[self.foreign_team.pk]))
            self.assertEqual(response.status_code, 404)
        self.assertTrue(Team.objects.filter(pk=self.foreign_team.pk).exists())

    def test_get_shows_the_confirmation_and_deletes_nothing(self):
        response = self.client.get(reverse("team_delete", args=[self.team.pk]))
        self.assertContains(response, "3 members")
        self.assertNotContains(response, "Foreign team")
        self.assert_untouched()

    def test_non_admins_cannot_delete(self):
        url = reverse("team_delete", args=[self.team.pk])
        for user in (self.manager, self.emp, make_super_admin()):
            self.client.force_login(user)
            self.assertEqual(self.client.post(url).status_code, 403, user.role)
        self.assert_untouched()

    def test_a_failed_audit_write_keeps_team_members_and_rules(self):
        self.rule("a.exe", self.team)
        with patch("workforce.services.record_event", side_effect=RuntimeError("db down")):
            with self.assertRaises(RuntimeError):
                self.delete_team(move_to=self.team2.pk)
        self.assert_untouched()
        self.assertEqual(self.members(self.team2), {self.emp2.pk})
        self.assertEqual(ClassificationRule.objects.count(), 1)
        self.assertFalse(AuditLog.objects.filter(action="classification_rule.deleted").exists())


class DepartmentTests(Base):
    def rename(self, dept, name):
        return self.client.post(reverse("department_edit", args=[dept.pk]), {"name": name})

    def test_rename_saves_and_is_audited(self):
        self.rename(self.dept, "  Revenue  ")
        self.dept.refresh_from_db()
        self.assertEqual(self.dept.name, "Revenue")
        entry = AuditLog.objects.get(action="department.updated")
        self.assertEqual((entry.organization, entry.target_id), (self.org, str(self.dept.pk)))

    def test_rename_to_a_taken_or_blank_name_is_refused(self):
        for name in ("ops", " OPS ", "   ", "", "x" * 101):
            with self.subTest(name=name):
                self.assertEqual(self.rename(self.dept, name).status_code, 200)
        self.dept.refresh_from_db()
        self.assertEqual(self.dept.name, "Sales")
        self.assertFalse(AuditLog.objects.filter(action="department.updated").exists())

    def test_changing_only_the_case_of_its_own_name_is_allowed(self):
        self.rename(self.dept, "SALES")
        self.dept.refresh_from_db()
        self.assertEqual(self.dept.name, "SALES")

    def test_another_organizations_name_is_free_to_use(self):
        self.rename(self.dept, "Foreign dept")
        self.dept.refresh_from_db()
        self.assertEqual(self.dept.name, "Foreign dept")

    def test_another_organizations_department_cannot_be_renamed_or_deleted(self):
        self.assertEqual(self.rename(self.foreign_dept, "Hacked").status_code, 404)
        self.assertEqual(self.delete_dept(self.foreign_dept).status_code, 404)
        self.foreign_dept.refresh_from_db()
        self.assertEqual(self.foreign_dept.name, "Foreign dept")

    def test_delete_moves_people_and_teams_to_the_chosen_department(self):
        self.delete_dept(move_to=self.dept2.pk)
        self.assertEqual(EmployeeProfile.objects.get(user=self.emp).department, self.dept2)
        self.assertEqual(Team.objects.get(pk=self.team.pk).department, self.dept2)
        entry = AuditLog.objects.get(action="department.deleted")
        self.assertEqual((entry.actor, entry.organization), (self.admin, self.org))
        self.assertEqual(entry.target_id, str(self.dept.pk))
        self.assertIn(str(self.dept2.pk), entry.detail)

    def test_delete_without_destination_keeps_people_and_teams(self):
        self.delete_dept()
        self.assertIsNone(EmployeeProfile.objects.get(user=self.emp).department)
        self.assertIsNone(Team.objects.get(pk=self.team.pk).department)

    def test_bad_destinations_move_and_delete_nothing(self):
        for value in (self.foreign_dept.pk, self.dept.pk, "abc", "999999", "²", "9" * 30):
            with self.subTest(value=value):
                self.assertEqual(self.delete_dept(move_to=value).status_code, 200)
        self.assert_untouched()
        self.assertEqual(EmployeeProfile.objects.get(user=self.emp).department, self.dept)

    def test_get_deletes_nothing_and_offers_no_foreign_destination(self):
        response = self.client.get(reverse("department_delete", args=[self.dept.pk]))
        self.assertContains(response, "1 person and 1 team belong")
        self.assertNotContains(response, "Foreign dept")
        self.assert_untouched()

    def test_manager_cannot_rename_or_delete(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.rename(self.dept, "Mine").status_code, 403)
        self.assertEqual(self.delete_dept().status_code, 403)
        self.assert_untouched()

    def test_activity_feed_loads_after_a_team_and_department_are_deleted(self):
        self.delete_team()
        self.delete_dept()
        response = self.client.get(reverse("dashboard_organization"))
        self.assertContains(response, "deleted a team")
        self.assertContains(response, "deleted a department")


class CountTests(Base):
    def test_team_list_counts_managers_and_employees_separately(self):
        response = self.client.get(reverse("team_list"))
        counts = {t.name: (t.manager_count, t.employee_count) for t in response.context["listing"]["page"]}
        self.assertEqual(counts, {"Alpha": (1, 2), "Beta": (0, 1)})

    def test_a_removed_persons_old_record_is_not_counted_in_a_department(self):
        gone = make_user("gone@a.test", Role.EMPLOYEE, self.org)
        EmployeeProfile.objects.create(organization=self.org, user=gone, department=self.dept2)
        gone.memberships.update(status="ended", end_reason="removed")
        response = self.client.get(reverse("department_list"))
        counts = {d.name: d.people_count for d in response.context["listing"]["page"]}
        self.assertEqual(counts["Ops"], 0)
        self.assertContains(self.client.get(reverse("department_delete", args=[self.dept2.pk])), "0 people")

    def test_department_list_counts_only_this_organization(self):
        other = make_user("o@b.test", Role.EMPLOYEE, self.other_org)
        # A forged cross-organization row must not be counted.
        EmployeeProfile.objects.create(organization=self.other_org, user=other, department=self.dept)
        response = self.client.get(reverse("department_list"))
        counts = {d.name: (d.people_count, d.team_count) for d in response.context["listing"]["page"]}
        self.assertEqual(counts, {"Sales": (1, 1), "Ops": (0, 0)})
