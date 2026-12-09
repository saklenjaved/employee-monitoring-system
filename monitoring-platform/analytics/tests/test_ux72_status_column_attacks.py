"""UX-72 attacks: one "Status" column on the Admin dashboard Employees table, one set of words.

Written from the ticket: the same state must carry the same name on the dashboard, People and Deployment,
and a person who has not activated their account must not read "Not connected".
"""
from django.urls import reverse
from django.utils import timezone

from accounts.models import Membership, MembershipStatus, Role
from accounts.tests.factories import make_org, make_user
from analytics.tests.helpers import make_device
from analytics.tests.test_admin_dashboard_ux150_attacks import EmployeesTable, LayoutTestCase


def invite(user, organization):
    Membership.objects.update_or_create(
        user=user, defaults={"organization": organization, "status": MembershipStatus.PENDING, "role": Role.EMPLOYEE}
    )


class StatusWordsTests(LayoutTestCase):
    def status_of(self, name, **kwargs):
        rows = {row[0][1]: row for row in EmployeesTable(self.html(**kwargs)).body}
        return rows[name][1][1]

    def people_word_for(self, person):
        self.client.force_login(self.admin_a)
        page = self.client.get(reverse("person_list"))
        self.assertEqual(page.status_code, 200)
        return page.content.decode()

    def test_invited_person_uses_the_word_people_uses(self):
        invite(self.e4, self.org_a)
        self.assertIn("Pending activation", self.people_word_for(self.e4))
        self.assertEqual(self.status_of("Ed Four"), "Pending activation")

    def test_person_with_a_pc_and_a_pending_invite_reads_one_status_only(self):
        pc = make_device(self.e1)
        pc.last_seen_at = timezone.now()
        pc.save()
        invite(self.e1, self.org_a)
        html = self.html()
        row = {r[0][1]: r for r in EmployeesTable(html).body}["Erin One"]
        self.assertEqual(len(row[1][1].split()), 2)  # exactly the one two-word state
        self.assertNotIn("Monitoring", row[1][1])
        self.assertNotIn("Not connected", html)

    def test_pending_membership_with_no_role_is_not_an_invitation(self):
        Membership.objects.update_or_create(
            user=self.e4, defaults={"organization": self.org_a, "status": MembershipStatus.PENDING, "role": ""}
        )
        self.assertEqual(self.status_of("Ed Four"), "Not installed")

    def test_invite_state_survives_the_30_second_refresh(self):
        invite(self.e4, self.org_a)
        refreshed = {r[0][1]: r for r in EmployeesTable(self.html(refresh=True)).body}
        self.assertEqual(refreshed["Ed Four"][1][1], self.status_of("Ed Four"))
        self.assertNotEqual(refreshed["Ed Four"][1][1], "Not installed")

    def test_group_filter_keeps_the_invited_person_with_the_not_monitored_group(self):
        invite(self.e4, self.org_a)
        names = [r[0][1] for r in EmployeesTable(self.html(group="inactive")).body]
        self.assertIn("Ed Four", names)
        active = [r[0][1] for r in EmployeesTable(self.html(group="active")).body]
        self.assertNotIn("Ed Four", active)

    def test_group_filter_still_labels_status_the_same(self):
        invite(self.e4, self.org_a)
        rows = {r[0][1]: r for r in EmployeesTable(self.html(group="inactive")).body}
        self.assertEqual(rows["Ed Four"][1][1], self.status_of("Ed Four"))
        self.assertEqual(rows["Ed Four"][1][0].get("data-label"), "Status")

    def test_other_organizations_invite_for_same_person_name_never_marks_mine(self):
        other = make_org("Other Org")
        twin = make_user("ed@other.test", Role.EMPLOYEE, other, "Ed Four")
        invite(twin, other)
        self.assertEqual(self.status_of("Ed Four"), "Not installed")

    def test_manager_and_employee_cannot_open_the_admin_dashboard_table(self):
        for user in (self.manager1, self.e1):
            self.client.force_login(user)
            page = self.client.get(reverse("dashboard_organization"))
            self.assertNotIn(b"live-table", page.content)

    def test_other_admin_never_sees_my_people_in_the_table(self):
        invite(self.e4, self.org_a)
        html = self.html(user=self.admin_b)
        self.assertNotIn("Ed Four", html)
        self.assertNotIn("Erin One", html)

    def test_offline_pc_uses_the_deployment_word(self):
        from devices.views import MONITORING_LABELS

        pc = make_device(self.e2)
        pc.last_seen_at = timezone.now() - timezone.timedelta(days=2)
        pc.save()
        self.assertEqual(self.status_of("Eli Two"), MONITORING_LABELS["device_offline"][0])

    def test_installed_not_started_pc_uses_the_deployment_word(self):
        from devices.views import MONITORING_LABELS

        pc = make_device(self.e2)
        pc.last_seen_at = timezone.now()
        pc.save()
        self.assertEqual(self.status_of("Eli Two"), MONITORING_LABELS["ready_to_start"][0])

    def test_deactivated_person_is_not_shown_as_monitoring_state_alone(self):
        self.e4.is_active = False
        self.e4.save()
        self.assertEqual(self.status_of("Ed Four"), "Deactivated")

    def test_every_row_has_exactly_one_status_cell(self):
        self.add_every_pc_state()
        invite(self.e4, self.org_a)
        for row in EmployeesTable(self.html()).body:
            self.assertEqual(len(row), 7)
            self.assertEqual([a.get("data-label") for a, _ in row].count("Status"), 1)

    def test_old_column_words_are_gone_from_the_whole_page(self):
        self.add_every_pc_state()
        html = self.html()
        for word in ("Not connected", ">Online<", ">Uploading<", 'data-label="Agent"', 'data-label="Monitoring"'):
            self.assertNotIn(word, html)

    def test_name_with_html_is_escaped_in_the_row(self):
        self.e4.full_name = "<b>Ed</b>"
        self.e4.save()
        html = self.html()
        self.assertNotIn("<b>Ed</b>", html)
