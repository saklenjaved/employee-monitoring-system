"""Second round of adversarial tests for A4, A9, A10, A11 and A26: gaps the first round did not reach."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Membership, Role, User
from accounts.tests.factories import make_org, make_user
from audit.models import AuditLog
from common.listing import PAGE_SIZE
from devices.models import Device
from devices.tests.test_setup import make_device
from monitoring.models import MonitoringPolicy
from productivity.models import ClassificationRule
from screenshots.models import ScreenshotExclusion, ScreenshotPolicy
from workforce.models import Department, Team, UserTeam

ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def arabic(number):
    """The same number written with other Unicode decimal digits. A forged id that looks different."""
    return str(number).translate(ARABIC_DIGITS)


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org)
        cls.team = Team.objects.create(organization=cls.org, name="Alpha")
        cls.team2 = Team.objects.create(organization=cls.org, name="Beta")
        cls.foreign_team = Team.objects.create(organization=cls.other_org, name="Foreign")
        cls.foreign_dept = Department.objects.create(organization=cls.other_org, name="FD")
        UserTeam.objects.create(organization=cls.org, team=cls.team, user=cls.emp)
        UserTeam.objects.create(organization=cls.org, team=cls.team, user=cls.manager)

    def setUp(self):
        cache.clear()
        self.client.force_login(self.admin)

    def actions(self, action):
        return AuditLog.objects.filter(action=action)


class RoleGapTests(Base):
    def change(self, person, role):
        return self.client.post(reverse("person_change_role", args=[person.pk]), {"role": role}, follow=True)

    def test_a_removed_person_cannot_have_their_role_changed(self):
        gone = make_user("gone@a.test", Role.EMPLOYEE, self.org)
        gone.memberships.update(status="ended", end_reason="removed")
        self.change(gone, "manager")
        self.assertEqual(User.objects.get(pk=gone.pk).role, "employee")
        self.assertFalse(self.actions("user.role_changed").exists())

    def test_a_manager_made_employee_is_audited_and_their_pcs_are_not_touched(self):
        device = make_device(self.manager)
        self.change(self.manager, "employee")
        entry = self.actions("user.role_changed").get()
        self.assertEqual(entry.detail, "manager -> employee")
        self.assertEqual(entry.target_id, str(self.manager.pk))
        self.assertTrue(Device.objects.get(pk=device.pk).is_active)
        self.assertFalse(self.actions("device.revoked").exists())

    def test_a_manager_of_a_screenshot_excluded_team_cannot_be_demoted(self):
        ScreenshotExclusion.objects.create(organization=self.org, team=self.team)
        self.change(self.manager, "employee")
        self.assertEqual(Membership.objects.get(user=self.manager).role, "manager")
        self.assertTrue(UserTeam.objects.filter(user=self.manager, team=self.team).exists())
        self.assertFalse(self.actions("user.role_changed").exists())

    def test_the_admin_account_cannot_change_its_own_role(self):
        self.change(self.admin, "employee")
        self.assertEqual(User.objects.get(pk=self.admin.pk).role, "admin")
        self.assertFalse(self.actions("user.role_changed").exists())

    def test_an_employee_with_no_team_and_no_pc_changes_role_without_side_effect_audits(self):
        UserTeam.objects.filter(user=self.emp).delete()
        self.change(self.emp, "manager")
        self.assertEqual(User.objects.get(pk=self.emp.pk).role, "manager")
        self.assertFalse(self.actions("device.revoked").exists())
        self.assertFalse(self.actions("team.updated").exists())
        self.assertEqual(self.actions("user.role_changed").count(), 1)

    def test_role_change_in_a_second_organization_does_not_touch_the_first(self):
        twin = make_user("e@b.test", Role.EMPLOYEE, self.other_org)
        make_device(twin)
        self.change(self.emp, "manager")
        self.assertEqual(User.objects.get(pk=twin.pk).role, "employee")
        self.assertTrue(Device.objects.get(user=twin).is_active)


class AddToTeamGapTests(Base):
    def add(self, person, value):
        return self.client.post(reverse("person_add_team", args=[person.pk]), {"team": value}, follow=True)

    def test_a_foreign_team_id_written_in_other_digits_is_still_refused(self):
        self.add(self.emp, arabic(self.foreign_team.pk))
        self.assertFalse(UserTeam.objects.filter(team=self.foreign_team).exists())
        self.assertFalse(self.actions("team.updated").exists())

    def test_an_admin_account_cannot_be_added_to_a_team(self):
        self.assertEqual(self.add(self.admin, self.team2.pk).status_code, 404)
        self.assertFalse(UserTeam.objects.filter(user=self.admin).exists())

    def test_a_manager_added_to_a_team_is_audited_with_their_id_only(self):
        self.add(self.manager, self.team2.pk)
        entry = self.actions("team.updated").get()
        self.assertEqual(entry.organization, self.org)
        self.assertNotIn("@", entry.detail)


class TeamDeleteGapTests(Base):
    def delete_team(self, team, move_to=""):
        return self.client.post(reverse("team_delete", args=[team.pk]), {"move_to": move_to})

    def test_a_foreign_destination_in_other_digits_is_refused(self):
        self.delete_team(self.team, arabic(self.foreign_team.pk))
        self.assertTrue(Team.objects.filter(pk=self.team.pk).exists())
        self.assertFalse(UserTeam.objects.filter(team=self.foreign_team).exists())
        self.assertFalse(self.actions("team.deleted").exists())

    def test_deleting_the_same_team_twice_audits_once_and_the_second_is_not_found(self):
        self.delete_team(self.team)
        self.assertEqual(self.delete_team(self.team).status_code, 404)
        self.assertEqual(self.actions("team.deleted").count(), 1)

    def test_moving_to_a_team_that_already_has_every_member_adds_no_team_updated_entry(self):
        UserTeam.objects.create(organization=self.org, team=self.team2, user=self.emp)
        UserTeam.objects.create(organization=self.org, team=self.team2, user=self.manager)
        self.delete_team(self.team, self.team2.pk)
        self.assertFalse(self.actions("team.updated").exists())
        self.assertEqual(UserTeam.objects.filter(team=self.team2).count(), 2)

    def test_a_team_name_with_html_is_escaped_on_the_confirmation_page(self):
        evil = Team.objects.create(organization=self.org, name="<script>alert(1)</script>")
        page = self.client.get(reverse("team_delete", args=[evil.pk]))
        self.assertNotContains(page, "<script>alert(1)</script>")

    def test_team_rules_of_a_foreign_team_with_the_same_pattern_survive(self):
        theirs = ClassificationRule.objects.create(
            organization=self.other_org, item_type="app", pattern="a.exe", category="neutral", team=self.foreign_team
        )
        ClassificationRule.objects.create(
            organization=self.org, item_type="app", pattern="a.exe", category="neutral", team=self.team
        )
        self.delete_team(self.team)
        self.assertTrue(ClassificationRule.objects.filter(pk=theirs.pk).exists())
        self.assertEqual(self.actions("classification_rule.deleted").get().organization, self.org)

    def test_excluded_team_stays_deletable_after_the_exclusion_is_removed(self):
        exclusion = ScreenshotExclusion.objects.create(organization=self.org, team=self.team)
        self.delete_team(self.team)
        self.assertTrue(Team.objects.filter(pk=self.team.pk).exists())
        exclusion.delete()
        self.delete_team(self.team)
        self.assertFalse(Team.objects.filter(pk=self.team.pk).exists())

    def test_an_exclusion_of_another_team_does_not_block_this_delete(self):
        ScreenshotExclusion.objects.create(organization=self.org, team=self.team2)
        self.delete_team(self.team)
        self.assertFalse(Team.objects.filter(pk=self.team.pk).exists())


class DepartmentGapTests(Base):
    def test_foreign_destination_in_other_digits_moves_nothing(self):
        dept = Department.objects.create(organization=self.org, name="Sales")
        Team.objects.filter(pk=self.team.pk).update(department=dept)
        self.client.post(reverse("department_delete", args=[dept.pk]), {"move_to": arabic(self.foreign_dept.pk)})
        self.assertTrue(Department.objects.filter(pk=dept.pk).exists())
        self.assertFalse(Team.objects.filter(department=self.foreign_dept).exists())
        self.assertFalse(self.actions("department.deleted").exists())

    def test_deleting_twice_audits_once(self):
        dept = Department.objects.create(organization=self.org, name="Sales")
        url = reverse("department_delete", args=[dept.pk])
        self.client.post(url)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertEqual(self.actions("department.deleted").count(), 1)

    def test_a_department_name_with_html_is_escaped_in_the_list_and_delete_page(self):
        evil = Department.objects.create(organization=self.org, name="<b onmouseover=x>d</b>")
        for url in (reverse("department_list"), reverse("department_delete", args=[evil.pk])):
            self.assertNotContains(self.client.get(url), "<b onmouseover=x>")

    def test_employee_cannot_open_the_department_pages(self):
        dept = Department.objects.create(organization=self.org, name="Sales")
        self.client.force_login(self.emp)
        for name in ("department_edit", "department_delete"):
            self.assertEqual(self.client.get(reverse(name, args=[dept.pk])).status_code, 403)


class ActivationGapTests(Base):
    def set_active(self, value):
        return self.client.post(reverse("person_set_active", args=[self.emp.pk]), {"active": value}, follow=True)

    def test_deactivating_twice_audits_once_and_the_second_does_not_claim_a_disconnect(self):
        make_device(self.emp)
        self.set_active("0")
        response = self.set_active("0")
        self.assertNotContains(response, "PC disconnected")
        self.assertEqual(self.actions("user.deactivated").count(), 1)
        self.assertEqual(self.actions("device.revoked").count(), 1)

    def test_a_real_activation_is_audited_exactly_once(self):
        User.objects.filter(pk=self.emp.pk).update(is_active=False)
        self.set_active("1")
        self.set_active("1")
        self.assertEqual(self.actions("user.activated").count(), 1)

    def test_an_admin_cannot_change_their_own_status_and_nothing_is_revoked(self):
        make_device(self.admin)
        self.client.post(reverse("person_set_active", args=[self.admin.pk]), {"active": "0"})
        self.assertTrue(User.objects.get(pk=self.admin.pk).is_active)
        self.assertTrue(Device.objects.get(user=self.admin).is_active)


class DurationGapTests(Base):
    MONITORING = {
        "enabled": "on", "days": ["0", "1"], "start_time": "09:00", "end_time": "17:00",
        "sample_interval_seconds": "20", "idle_threshold_seconds": "600", "sync_interval_seconds": "90",
        "timezone": "Asia/Kolkata", "monitoring_minutes": "60",
    }

    def test_saving_the_same_monitoring_form_twice_writes_no_second_audit_entry_and_no_version_bump(self):
        self.client.post(reverse("policy_settings"), self.MONITORING)
        count = AuditLog.objects.count()
        versions = (
            MonitoringPolicy.objects.get(organization=self.org).version,
            ScreenshotPolicy.objects.get(organization=self.org).version,
        )
        self.client.post(reverse("policy_settings"), self.MONITORING)
        self.assertEqual(AuditLog.objects.count(), count)
        self.assertEqual(
            (
                MonitoringPolicy.objects.get(organization=self.org).version,
                ScreenshotPolicy.objects.get(organization=self.org).version,
            ),
            versions,
        )

    def test_saving_screenshot_settings_keeps_every_monitoring_value(self):
        self.client.post(reverse("policy_settings"), self.MONITORING)
        before = MonitoringPolicy.objects.filter(organization=self.org).values().get()
        self.client.post(
            reverse("screenshot_settings"),
            {"enabled": "on", "interval_seconds": "600", "retention_days": "30", "blur_level": "none"},
        )
        self.assertEqual(MonitoringPolicy.objects.filter(organization=self.org).values().get(), before)
        self.assertEqual(ScreenshotPolicy.objects.get(organization=self.org).monitoring_minutes, 60)

    def test_the_other_organizations_duration_is_untouched_by_a_save(self):
        ScreenshotPolicy.objects.create(organization=self.other_org, monitoring_minutes=200)
        self.client.post(reverse("policy_settings"), self.MONITORING)
        self.assertEqual(ScreenshotPolicy.objects.get(organization=self.other_org).monitoring_minutes, 200)


class RuleGapTests(Base):
    def rule(self, org, pattern="a.exe", team=None):
        return ClassificationRule.objects.create(
            organization=org, item_type="app", pattern=pattern, category="neutral", team=team
        )

    def test_deleting_an_own_rule_removes_only_it_and_audits_once(self):
        mine, other_mine = self.rule(self.org, "a.exe"), self.rule(self.org, "b.exe")
        url = reverse("rule_delete", args=[mine.pk])
        self.client.post(url)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertEqual(list(ClassificationRule.objects.values_list("pk", flat=True)), [other_mine.pk])
        entry = self.actions("classification_rule.deleted").get()
        self.assertEqual((entry.actor, entry.organization), (self.admin, self.org))

    def test_get_and_employee_cannot_delete_a_rule(self):
        mine = self.rule(self.org)
        url = reverse("rule_delete", args=[mine.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.force_login(self.emp)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertTrue(ClassificationRule.objects.filter(pk=mine.pk).exists())

    def test_rules_page_shows_the_team_name_of_a_team_rule(self):
        self.rule(self.org, "t.exe", team=self.team)
        self.assertContains(self.client.get(reverse("rule_list")), "Alpha")

    def test_bulk_classify_is_capped_at_one_page(self):
        items = [f"app|prog{i}.exe" for i in range(PAGE_SIZE + 5)]
        self.client.post(
            reverse("unclassified_classify_many"), {"item": items, "category": "productive", "team": ""}
        )
        self.assertEqual(ClassificationRule.objects.count(), PAGE_SIZE)
        self.assertEqual(self.actions("classification_rule.created").count(), PAGE_SIZE)

    def test_a_foreign_team_in_other_digits_makes_no_rule_single_or_bulk(self):
        forged = arabic(self.foreign_team.pk)
        self.client.post(
            reverse("unclassified_classify"),
            {"item_type": "app", "name": "x.exe", "category": "productive", "team": forged},
        )
        self.client.post(
            reverse("unclassified_classify_many"), {"item": ["app|y.exe"], "category": "productive", "team": forged}
        )
        self.assertFalse(ClassificationRule.objects.exists())

    def test_the_same_item_for_a_team_and_for_the_whole_organization_are_two_rules(self):
        self.client.post(
            reverse("unclassified_classify_many"), {"item": ["app|x.exe"], "category": "productive", "team": ""}
        )
        self.client.post(
            reverse("unclassified_classify_many"),
            {"item": ["app|x.exe"], "category": "productive", "team": self.team.pk},
        )
        self.assertEqual(ClassificationRule.objects.filter(pattern="x.exe").count(), 2)

    def test_an_item_name_containing_a_pipe_keeps_the_whole_name(self):
        self.client.post(
            reverse("unclassified_classify_many"), {"item": ["website|a.com/x|y"], "category": "neutral", "team": ""}
        )
        self.assertFalse(ClassificationRule.objects.filter(pattern="a.com/x").exists())

    def test_audit_detail_of_a_rule_deletion_holds_no_email(self):
        mine = self.rule(self.org)
        self.client.post(reverse("rule_delete", args=[mine.pk]))
        self.assertNotIn("@", self.actions("classification_rule.deleted").get().detail)
        self.assertLess(timezone.now() - self.actions("classification_rule.deleted").get().created_at, timedelta(minutes=1))
