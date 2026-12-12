"""UX-54 attacks: with the "System status" bar gone, nothing it warned about may be lost, leaked or hidden."""
import re
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from analytics.tests.helpers import make_device, with_fresh_totals
from analytics.tests.test_dashboards import DashboardTestCase
from devices.models import Device, MonitoringStart

# A day with no usage data, so no "unclassified" row gets in the way of the device rows.
QUIET = {"start": "2026-01-05", "end": "2026-01-05"}
REMOVED = (
    "System status", "All systems are running smoothly", "Some devices need attention",
    "Monitoring starts:", "status-bar",
)


def attention(response):
    """The Needs attention section only, with runs of white space collapsed."""
    html = response.content.decode()
    section = re.search(r'<section[^>]*aria-label="Needs attention">(.*?)</section>', html, re.S).group(1)
    return " ".join(section.split())


def summary_line(response):
    """What the Admin sees while the panel is closed."""
    return re.search(r"<summary[^>]*>(.*?)</summary>", attention(response)).group(1)


@with_fresh_totals
class AttentionAfterTheBarTests(DashboardTestCase):
    """Organization A is healthy to start with: everyone signed in, and each employee has one online PC."""

    def setUp(self):
        User.objects.filter(organization=self.org_a).update(last_login=timezone.now())
        self.pcs = {user: self.online_pc(user, f"PC-{user.pk}") for user in (self.e1, self.e2, self.e3, self.e4)}

    def online_pc(self, user, name):
        device = make_device(user, name)
        self.change(device, last_seen_at=timezone.now(), monitoring_state="active")
        # Monitored, so the PC is not waiting for a start (UX-140).
        now = timezone.now()
        MonitoringStart.objects.create(
            organization=user.organization, user=user, device=device, status=MonitoringStart.Status.CONFIRMED,
            expires_at=now, confirmed_at=now, authorized_until=now + timedelta(hours=8),
        )
        return device

    def change(self, device, **fields):
        Device.objects.filter(pk=device.pk).update(**fields)

    def go_offline(self, user):
        self.change(self.pcs[user], last_seen_at=timezone.now() - timedelta(hours=2))

    def report_error(self, user):
        self.change(self.pcs[user], last_error_code="sync_failed")

    def page(self):
        return self.get(self.admin_a, "dashboard_organization", **QUIET)

    def assert_no_bar(self, response):
        for text in REMOVED:
            self.assertNotContains(response, text)

    def test_a_healthy_organization_says_all_clear_and_shows_no_warning(self):
        page = self.page()
        self.assert_no_bar(page)
        self.assertIn("All clear", summary_line(page))
        self.assertIn("Nothing needs your attention right now.", attention(page))
        self.assertNotContains(page, 'class="notif"')

    def test_an_offline_pc_alone_is_counted_and_its_link_opens_a_list_that_shows_it(self):
        self.go_offline(self.e1)
        page = self.page()
        self.assert_no_bar(page)
        # Erin's PC is offline, so she is counted only in the offline row, not also under "no PC set up" (UX-219).
        self.assertNotIn("open", summary_line(page))
        self.assertNotIn("no PC set up", attention(page))
        self.assertIn("1 device with status Device offline.", attention(page))
        self.assertNotIn("with status Connection failed", attention(page))
        self.assertNotIn("Nothing needs your attention", attention(page))
        link = reverse("deployment") + "?connection=offline#employees"
        self.assertIn(f'href="{link}">Show Device offline</a>', attention(page))
        table = self.client.get(link).content.decode().split('class="dep-table"')[1].split("</table>")[0]
        erin = table.split("Erin One")[1].split("</tr>")[0]
        self.assertIn("Device offline", erin)

    def test_a_device_error_alone_is_listed_and_its_link_opens_that_employee_only(self):
        self.report_error(self.e1)
        page = self.page()
        self.assert_no_bar(page)
        self.assertIn("1 device with status Connection failed.", attention(page))
        self.assertNotIn("with status Device offline", attention(page))
        self.assertNotIn("Nothing needs your attention", attention(page))
        link = reverse("deployment") + "?connection=failed#employees"
        self.assertIn(f'href="{link}"', attention(page))

        target = self.client.get(link.split("#")[0])
        self.assertEqual(target.status_code, 200)
        self.assertContains(target, 'id="employees"')
        self.assertEqual([row["name"] for row in target.context["rows"]], ["Erin One"])

    def test_a_device_error_alone_is_not_called_all_clear(self):
        # The removed bar warned about this. The panel is closed by default, so its summary is all the Admin sees.
        self.report_error(self.e1)
        self.assertNotIn("All clear", summary_line(self.page()))

    def test_offline_and_error_on_different_pcs_are_both_listed(self):
        self.go_offline(self.e1)
        self.go_offline(self.e2)
        self.report_error(self.e3)
        page = self.page()
        self.assert_no_bar(page)
        self.assertIn("2 devices with status Device offline.", attention(page))
        self.assertIn("1 device with status Connection failed", attention(page))
        self.assertNotIn("All clear", summary_line(page))

    def test_offline_and_error_on_the_same_pc_are_both_listed(self):
        self.go_offline(self.e1)
        self.report_error(self.e1)
        page = self.page()
        self.assertIn("1 device with status Device offline.", attention(page))
        self.assertIn("1 device with status Connection failed", attention(page))

    def test_a_revoked_pc_with_an_old_error_raises_nothing(self):
        old = make_device(self.e1, "OLD")
        self.change(old, is_active=False, last_error_code="sync_failed")
        page = self.page()
        self.assertIn("All clear", summary_line(page))
        self.assertIn("Nothing needs your attention right now.", attention(page))

    def test_another_organizations_broken_pcs_never_count(self):
        for number in range(3):
            theirs = make_device(self.e_b, f"B-SECRET-PC-{number}")
            self.change(theirs, last_error_code="sync_failed")  # never seen, so offline too
        page = self.page()
        self.assertIn("All clear", summary_line(page))
        self.assertIn("Nothing needs your attention right now.", attention(page))
        self.assertNotContains(page, "B-SECRET-PC")
        self.assertNotContains(page, "Bea Secret")

        self.report_error(self.e1)
        self.go_offline(self.e1)
        page = self.page()
        self.assertIn("1 device with status Device offline.", attention(page))
        self.assertIn("1 device with status Connection failed", attention(page))
        target = self.client.get(reverse("deployment"), {"connection": "failed"})
        self.assertNotContains(target, "Bea Secret")
        self.assertNotContains(target, "B-SECRET-PC")

    def test_an_organization_id_in_the_query_does_not_switch_the_warnings_to_another_organization(self):
        theirs = make_device(self.e_b, "B-SECRET-PC")
        self.change(theirs, last_error_code="sync_failed")
        page = self.get(self.admin_a, "dashboard_organization", organization_id=self.org_b.pk, **QUIET)
        self.assertIn("Nothing needs your attention right now.", attention(page))
        self.assertNotContains(page, "Bea Secret")

    def test_managers_employees_and_super_admins_get_no_device_warnings(self):
        self.go_offline(self.e1)
        self.report_error(self.e1)
        for user in (self.manager1, self.e1, self.super_admin):
            with self.subTest(role=user.role):
                response = self.get(user, "dashboard_organization", **QUIET)
                self.assertEqual(response.status_code, 403)
                self.assertNotContains(response, "with status Device offline", status_code=403)
                self.assertNotContains(response, "with status Connection failed", status_code=403)

    def test_a_signed_out_visitor_is_sent_to_sign_in(self):
        self.report_error(self.e1)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_start_records_in_the_range_bring_back_no_start_counts(self):
        for status in (MonitoringStart.Status.PENDING, MonitoringStart.Status.CONFIRMED):
            MonitoringStart.objects.create(
                organization=self.org_a, user=self.e1, device=self.pcs[self.e1], status=status,
                expires_at=timezone.now() + timedelta(minutes=10),
            )
        today = timezone.now().date()
        page = self.get(self.admin_a, "dashboard_organization", start=str(today - timedelta(days=1)), end=str(today))
        self.assertEqual(page.status_code, 200)
        self.assert_no_bar(page)
        self.assertNotContains(page, "requested,")

    def test_the_csv_export_and_live_panel_still_work(self):
        self.report_error(self.e1)
        export = self.get(self.admin_a, "dashboard_organization_export")
        self.assertEqual(export.status_code, 200)
        lines = export.content.decode().splitlines()
        self.assertEqual(lines[0], "Employee,Team,Monitoring,Agent status")
        self.assertEqual(len(lines), 5)  # the header and the four employees of organization A
        panel = self.get(self.admin_a, "dashboard_live")
        self.assertEqual(panel.status_code, 200)
        self.assert_no_bar(panel)


@with_fresh_totals
class EmptyOrganizationDashboardTests(DashboardTestCase):
    """A brand new organization: one Admin, no people, no PCs, no data."""

    def test_every_period_choice_renders_without_the_bar(self):
        admin = make_user("admin@new.test", Role.ADMIN, make_org("New Org"))
        self.client.force_login(admin)
        queries = (
            {}, {"preset": "day"}, {"preset": "week"}, {"preset": "month"}, {"preset": "custom"},
            {"start": "2026-11-01", "end": "2026-11-30"},
            {"start": "2026-11-30", "end": "2026-11-01"},  # backwards
            {"start": "not-a-date", "end": ""},
            {"preset": "nonsense"},
        )
        for query in queries:
            with self.subTest(query=query):
                response = self.client.get(reverse("dashboard_organization"), query)
                self.assertEqual(response.status_code, 200)
                for text in REMOVED:
                    self.assertNotContains(response, text)
                self.assertIn("All clear", summary_line(response))
                self.assertIn("Nothing needs your attention right now.", attention(response))
                self.assertNotContains(response, "Erin One")
