"""UX-140, second set of attacks (adversarial tester).

The ticket: the Admin dashboard must ask for a start on PCs that show "Installed – Not started", the row and
the tile must link to a Deployment list of exactly those PCs, and one figure has one definition
(ui-ux-standard 0.1 and 0.3). Expected values are worked out by hand.
"""
import html
import re
from datetime import timedelta
from unittest import mock

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_super_admin
from audit.models import AuditLog
from devices.models import Device, MonitoringStart
from workforce.models import Team, UserTeam

from .test_error_pc_list_attacks import Base, pc
from .test_ready_to_start_attacks import ready, start

ROW_TEXT = re.compile(r"(\d+) PCs? installed, waiting for monitoring to start\.")
TILE_LINK = re.compile(r'<a class="kpi-link"[^>]*href="([^"]+)">(\d+) PCs? waiting to start</a>')
ROW_LINK = re.compile(r'waiting for monitoring to start\.</span><a [^>]*class="go" href="([^"]+)"')
FILTER = "ready_to_start"


class Ux140Base(Base):
    def setUp(self):
        User.objects.filter(organization=self.org_a).update(last_login=timezone.now())

    def signed_in(self, name, role=Role.EMPLOYEE, organization=None):
        user = self.person(name, role, organization)
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())
        return user

    def page(self, url=None, user=None):
        self.client.force_login(user or self.admin_a)
        return self.client.get(url or reverse("dashboard_organization"))

    def row_number(self, response):
        found = ROW_TEXT.search(response.content.decode())
        return int(found.group(1)) if found else 0

    def listed(self):
        response = self.page(reverse("deployment") + f"?connection={FILTER}")
        return sorted(row["device_name"] for row in response.context["rows"])


class FiguresAgreeTests(Ux140Base):
    def mixed_organization(self):
        """Three people whose one PC is "Installed – Not started", and four who are in other states."""
        for name, device in (("Rita Ready", "R1"), ("Ravi Ready", "R2"), ("Rosa Ready", "R3")):
            ready(self.signed_in(name), device)
        start(ready(self.signed_in("Ann Active"), "ACTIVE"), MonitoringStart.Status.CONFIRMED, agent_state="active")
        start(ready(self.signed_in("Sam Starting"), "STARTING"), MonitoringStart.Status.PENDING)
        pc(self.signed_in("Erik Error"), "ERROR")
        self.signed_in("Nora Nopc")

    def test_table_badges_row_tile_and_followed_links_all_say_three(self):
        self.mixed_organization()
        dashboard = self.page()
        body = dashboard.content.decode()

        # The Employees table is where the ticket saw the stuck PCs.
        table = body.split('id="employee-monitoring"', 1)[1]
        self.assertEqual(table.count(">Installed – Not started</span>"), 3)
        self.assertEqual(self.row_number(dashboard), 3)
        # UX-288: the tile has no second link, so the row is the one door to the list.
        self.assertIsNone(TILE_LINK.search(body))

        for href in (ROW_LINK.search(body).group(1),):
            followed = self.page(html.unescape(href).split("#")[0])
            self.assertEqual(followed.status_code, 200)
            self.assertEqual(sorted(r["device_name"] for r in followed.context["rows"]), ["R1", "R2", "R3"])
            self.assertContains(followed, f'id="{href.split("#")[1]}"')

    def test_the_waiting_pcs_add_exactly_one_row_to_the_badge(self):
        # The same people without and with a start already confirmed: only the waiting PCs differ.
        devices = [ready(self.signed_in("Rita Ready"), "R1"), ready(self.signed_in("Ravi Ready"), "R2")]
        waiting = self.page().context["live"]["attention_count"]
        for device in devices:
            start(device, MonitoringStart.Status.CONFIRMED, agent_state="active")
        after = self.page()

        self.assertEqual(waiting - after.context["live"]["attention_count"], 1)
        self.assertEqual(self.row_number(after), 0)

    def test_a_pc_whose_monitoring_time_ran_out_waits_for_a_start_again(self):
        # Architecture 5.4.4: when the monitoring time expires, the Admin has to click Start again.
        device = ready(self.signed_in("Rita Ready"), "RITA-PC")
        start(device, MonitoringStart.Status.CONFIRMED, agent_state="active")
        self.assertEqual(self.row_number(self.page()), 0)
        MonitoringStart.objects.filter(device=device).update(authorized_until=timezone.now() - timedelta(seconds=1))

        self.assertEqual(self.row_number(self.page()), 1)
        self.assertEqual(self.listed(), ["RITA-PC"])

    def test_an_old_unanswered_approval_request_does_not_hide_a_waiting_pc(self):
        device = ready(self.signed_in("Rita Ready"), "RITA-PC")
        start(device, MonitoringStart.Status.AWAITING_CONSENT, expires_in=-timedelta(seconds=1))

        self.assertEqual(self.row_number(self.page()), 1)
        self.assertEqual(self.listed(), ["RITA-PC"])

    def test_the_listed_pc_leads_to_a_page_that_offers_start_and_start_clears_the_row(self):
        person = self.signed_in("Rita Ready")
        ready(person, "RITA-PC")
        listed = self.page(reverse("deployment") + f"?connection={FILTER}")
        person_page = reverse("person_detail", args=[person.pk])
        self.assertContains(listed, f'href="{person_page}"')
        start_url = reverse("admin_monitoring_start", args=[person.pk])
        self.assertContains(self.page(person_page), f'action="{start_url}"')

        self.client.post(start_url)

        self.assertEqual(self.row_number(self.page()), 0)
        self.assertEqual(self.listed(), [])


class ScopeAndRoleTests(Ux140Base):
    def test_a_pc_recorded_under_another_organization_is_not_counted_here(self):
        # Ownership is the PC's organization AND the person's. A left-over row after a move must show nowhere.
        ready(self.signed_in("Moved Away"), "NOW-IN-B", organization=self.org_b)
        ready(self.signed_in("Bea Secret", organization=self.org_b), "STILL-IN-A", organization=self.org_a)

        dashboard = self.page()
        self.assertEqual(dashboard.context["live"]["ready_to_start_count"], 0)
        self.assertNotContains(dashboard, "waiting to start")
        self.assertNotContains(self.page(reverse("dashboard_live")), "waiting to start")
        self.assertEqual(self.listed(), [])

    def test_manager_employee_and_super_admin_cannot_open_the_figure_or_the_list(self):
        person = self.signed_in("Rita Ready")
        ready(person, "SECRET-READY-PC")
        manager = self.signed_in("Max Manager", Role.MANAGER)
        team = Team.objects.create(organization=self.org_a, name="Ops")
        for member in (manager, person):
            UserTeam.objects.create(organization=self.org_a, team=team, user=member)
        for user in (manager, person, make_super_admin()):
            for url in (reverse("deployment") + f"?connection={FILTER}", reverse("dashboard_live")):
                response = self.page(url, user=user)
                self.assertIn(response.status_code, (403, 404), f"{user.role} {url}")
                self.assertNotContains(response, "SECRET-READY-PC", status_code=response.status_code)
                self.assertNotContains(response, "waiting to start", status_code=response.status_code)

    def test_a_signed_out_visitor_is_sent_to_sign_in(self):
        ready(self.signed_in("Rita Ready"), "SECRET-READY-PC")
        for url in (reverse("deployment") + f"?connection={FILTER}", reverse("dashboard_live")):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("login"), response["Location"])

    def test_looking_at_the_figure_and_the_list_starts_nothing_and_audits_no_start(self):
        ready(self.signed_in("Rita Ready"), "RITA-PC")
        self.page()
        self.page(reverse("dashboard_live"))
        self.listed()

        self.assertEqual(MonitoringStart.objects.count(), 0)
        self.assertEqual(AuditLog.objects.filter(action__startswith="monitoring.").count(), 0)


class ScaleTests(Ux140Base):
    def queries_for_the_tiles(self):
        self.client.force_login(self.admin_a)
        with CaptureQueriesContext(connection) as captured:
            self.client.get(reverse("dashboard_live"))
        return len(captured)

    def test_the_ten_second_refresh_does_not_cost_more_queries_for_more_waiting_pcs(self):
        ready(self.signed_in("Rita Ready"), "R0")
        one = self.queries_for_the_tiles()
        for number in range(1, 15):
            ready(self.signed_in(f"Person {number}"), f"R{number}")

        self.assertEqual(self.queries_for_the_tiles(), one)
        self.assertEqual(Device.objects.count(), 15)

    def test_a_pc_not_seen_for_the_online_limit_leaves_the_figure_and_the_list_together(self):
        # 15 minutes is "online". One second past it the PC is offline: neither place may keep it.
        seen = timezone.now()
        device = ready(self.signed_in("Rita Ready"), "RITA-PC")
        Device.objects.filter(pk=device.pk).update(last_seen_at=seen)
        for seconds, expected in ((15 * 60 - 1, ["RITA-PC"]), (15 * 60 + 1, [])):
            with mock.patch("django.utils.timezone.now", return_value=seen + timedelta(seconds=seconds)):
                self.assertEqual(self.row_number(self.page()), len(expected), seconds)
                self.assertEqual(self.listed(), expected, seconds)
