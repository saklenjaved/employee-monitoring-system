"""UX-56 attacks: the Admin landing page answers "what needs attention now" first, with at most six widgets.

Intent, from the ticket and the owner's decisions (not from the template):
- "Needs attention" is open by default, directly under the key numbers. It shows "All clear" when nothing needs
  the Admin, and lists every reason it counts as needing attention.
- Monitoring overview and Team performance share one row, after Needs attention.
- Top applications has its own row.
- The Employees table stays on the dashboard, and its refresh still works.
- Device status, Screenshot activity, Departments and Top websites leave the dashboard.
- The page holds at most six widgets, under any data.
- Another organization's people, PCs, apps and counts never show. Managers and Employees never reach the page.
"""
import re
from datetime import timedelta
from html.parser import HTMLParser

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from analytics.models import ItemUsageDaily
from devices.models import PairingRequest
from monitoring.models import MonitoringPolicy
from workforce.models import Team, UserTeam

from analytics.tests.helpers import make_device, with_fresh_totals

DAY = "2026-11-02"
RANGE_QUERY = {"start": DAY, "end": DAY}


class _TagBalance(HTMLParser):
    """Records tags that are opened and closed in the wrong order. Only the structural tags are checked."""

    WATCHED = {"section", "details", "div", "ul", "ol", "table"}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag in self.WATCHED:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag not in self.WATCHED:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        else:
            self.errors.append(f"unexpected </{tag}> with open {self.stack[-1:] or 'nothing'}")


def _attention_section(page):
    start = page.index('aria-label="Needs attention"')
    return page[start : page.index("</section>", start)]


def _attention_count_text(page):
    match = re.search(r'<span class="attn-count[^"]*">([^<]*)</span>', page)
    return match.group(1) if match else ""  # no bar text while rows are open (UX-286)


class AdminDashboardUx56AttackBase(TestCase):
    def setUp(self):
        self.org = make_org("UX56 Org A")
        self.admin = make_user("admin@ux56a.test", Role.ADMIN, self.org, "Ada Admin")
        self._mark_signed_in(self.org)

    def _mark_signed_in(self, organization):
        # A user who never signed in counts as "not signed in yet". Mark everyone signed in so only
        # the condition under test changes the attention list.
        User.objects.filter(organization=organization).update(last_login=timezone.now())

    def get(self, query=None):
        self.client.force_login(self.admin)
        return self.client.get(reverse("dashboard_organization"), query or {})

    def page(self, query=None):
        response = self.get(query)
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def make_offline_pc(self, user, name="Offline PC"):
        device = make_device(user, name)
        device.last_seen_at = timezone.now() - timedelta(days=3)
        device.save(update_fields=["last_seen_at"])
        return device


class AccessAttacks(AdminDashboardUx56AttackBase):
    def test_manager_cannot_open_the_admin_dashboard(self):
        manager = make_user("mgr@ux56a.test", Role.MANAGER, self.org, "Mona Manager")
        self.client.force_login(manager)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotEqual(response.status_code, 200)
        self.assertNotIn(b"Needs attention", response.content)

    def test_employee_cannot_open_the_admin_dashboard(self):
        employee = make_user("emp@ux56a.test", Role.EMPLOYEE, self.org, "Eli Employee")
        self.client.force_login(employee)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotEqual(response.status_code, 200)
        self.assertNotIn(b"Needs attention", response.content)

    def test_anonymous_visitor_is_sent_to_sign_in_and_sees_no_data(self):
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotEqual(response.status_code, 200)
        self.assertNotIn(b"Needs attention", response.content)


@with_fresh_totals
class TenantAttacks(AdminDashboardUx56AttackBase):
    def test_other_organizations_people_pcs_and_apps_do_not_show(self):
        org_b = make_org("UX56 Org B")
        admin_b_user = make_user("admin@ux56b.test", Role.ADMIN, org_b, "Bo Admin")
        bea = make_user("bea@ux56b.test", Role.EMPLOYEE, org_b, "Bea ZetaSecret")
        self._mark_signed_in(org_b)
        pc = self.make_offline_pc(bea, "ZetaPC-B")
        ItemUsageDaily.objects.create(
            organization=org_b, user=bea, date=DAY, item_type="app", name="ZetaAppB", seconds=600
        )
        team_b = Team.objects.create(organization=org_b, name="TeamZetaB")
        UserTeam.objects.create(organization=org_b, team=team_b, user=bea)
        self.assertIsNotNone(pc.pk)
        # Control: org B's own admin sees this data, so the absence checks below are not vacuous.
        self.client.force_login(admin_b_user)
        control = self.client.get(reverse("dashboard_organization"), RANGE_QUERY).content.decode()
        # The dashboard shows names and counts, not PC names, so the control uses what it does show.
        for seen in ("Bea ZetaSecret", "ZetaAppB", "1 device with status Device offline"):
            self.assertIn(seen, control)

        page = self.page(RANGE_QUERY)
        for secret in ("Bea ZetaSecret", "ZetaPC-B", "ZetaAppB", "TeamZetaB"):
            self.assertNotIn(secret, page)
        # Org B's offline PC must not raise an attention row on org A's page.
        self.assertNotIn("with status Device offline", page)
        self.assertIn("All clear", page)

    def test_other_organizations_pending_pcs_and_policy_do_not_affect_my_page(self):
        org_b = make_org("UX56 Org B pending")
        PairingRequest.objects.create(
            poll_token_hash="a" * 64,
            device_name="ZetaPending-B",
            os_version="Windows 11",
            agent_version="0.1.0",
            organization=org_b,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        MonitoringPolicy.objects.create(organization=org_b, enabled=False)

        page = self.page()
        self.assertNotIn("ZetaPending-B", page)
        self.assertNotIn("Monitoring is turned off", page)
        self.assertIn("All clear", page)

    def test_range_parameters_do_not_pull_other_organization_usage(self):
        org_b = make_org("UX56 Org B range")
        bea = make_user("bea-range@ux56b.test", Role.EMPLOYEE, org_b, "Bea Range")
        ItemUsageDaily.objects.create(
            organization=org_b, user=bea, date=DAY, item_type="app", name="ZetaRangeApp", seconds=900
        )
        # Control: the data reaches org B's own page for the same range.
        org_b_admin = make_user("admin-range@ux56b.test", Role.ADMIN, org_b, "Range Admin")
        self.client.force_login(org_b_admin)
        control = self.client.get(reverse("dashboard_organization"), RANGE_QUERY).content.decode()
        self.assertIn("ZetaRangeApp", control)
        page = self.page(RANGE_QUERY)
        self.assertNotIn("ZetaRangeApp", page)


class LayoutAttacks(AdminDashboardUx56AttackBase):
    def test_attention_panel_is_first_and_open_under_the_key_numbers(self):
        page = self.page()
        key = page.index('aria-label="Key numbers"')
        attention = page.index('aria-label="Needs attention"')
        self.assertLess(key, attention)
        self.assertIn('<details class="attn-details" open>', page)

    def test_monitoring_overview_and_team_performance_share_one_row(self):
        page = self.page()
        start = page.index('aria-label="Monitoring overview and team performance"')
        block = page[start : page.index("</section>", start)]
        self.assertIn("<h2>Monitoring overview</h2>", block)
        self.assertIn("<h2>Team performance</h2>", block)
        self.assertLess(page.index('aria-label="Needs attention"'), start)

    def test_top_applications_has_its_own_section_after_the_shared_row(self):
        page = self.page()
        apps = page.index('aria-label="Applications"')
        shared = page.index('aria-label="Monitoring overview and team performance"')
        self.assertGreater(apps, shared)
        block = page[apps : page.index("</section>", apps)]
        self.assertIn("<h2>Top applications</h2>", block)
        self.assertNotIn("Team performance", block)

    def test_employees_table_stays_on_the_dashboard_with_its_refresh_section(self):
        page = self.page()
        self.assertIn('id="employee-monitoring"', page)
        self.assertIn('id="employees-title"', page)
        self.assertIn('<table class="live-table">', page)

    def test_removed_widgets_are_not_on_the_dashboard(self):
        page = self.page()
        for removed in ("<h2>Device status</h2>", "<h2>Screenshot activity</h2>", "<h2>Departments</h2>",
                        "<h2>Top websites</h2>", 'id="usage-title"', 'id="analytics-title"',
                        "data-shot-bars", 'class="donut'):
            self.assertNotIn(removed, page)

    def test_removed_widgets_stay_removed_with_data_in_every_area(self):
        # Give the org devices, apps and websites, so the removed cards would have content to show.
        employee = make_user("emp-data@ux56a.test", Role.EMPLOYEE, self.org, "Dana Data")
        self._mark_signed_in(self.org)
        self.make_offline_pc(employee, "Data PC")
        ItemUsageDaily.objects.create(
            organization=self.org, user=employee, date=DAY, item_type="website", name="site-data.test", seconds=60
        )
        page = self.page(RANGE_QUERY)
        self.assertNotIn("<h2>Top websites</h2>", page)
        self.assertNotIn("<h2>Device status</h2>", page)
        self.assertNotIn("<h2>Departments</h2>", page)


@with_fresh_totals
class WidgetCountAttacks(AdminDashboardUx56AttackBase):
    LABELS = (
        'aria-label="Key numbers"',
        'aria-label="Needs attention"',
        'aria-label="Monitoring overview and team performance"',
        'aria-label="Applications"',
        'id="employee-monitoring"',
    )

    def assert_at_most_six_widgets(self, page):
        widgets = len(re.findall(r'<section class="section', page))
        self.assertLessEqual(widgets, 6)
        for label in self.LABELS:
            self.assertEqual(page.count(label), 1, label)
        self.assertEqual(widgets, 5)

    def test_empty_organization_has_at_most_six_widgets(self):
        # No teams, no apps, no employees except the Admin, no PCs.
        page = self.page()
        self.assert_at_most_six_widgets(page)
        self.assertIn("Nothing needs your attention right now.", page)

    def test_monitoring_off_and_pending_pcs_keep_six_or_fewer_widgets(self):
        MonitoringPolicy.objects.create(organization=self.org, enabled=False)
        PairingRequest.objects.create(
            poll_token_hash="b" * 64,
            device_name="Pending PC",
            os_version="Windows 11",
            agent_version="0.1.0",
            organization=self.org,
            expires_at=timezone.now() + timedelta(hours=1),
        )
        page = self.page()
        self.assert_at_most_six_widgets(page)
        self.assertIn("Monitoring is turned off", page)

    def test_busy_organization_with_many_employees_keeps_six_or_fewer_widgets(self):
        team = Team.objects.create(organization=self.org, name="Busy Team")
        for index in range(25):
            person = make_user(f"busy{index}@ux56a.test", Role.EMPLOYEE, self.org, f"Busy Person {index:02d}")
            UserTeam.objects.create(organization=self.org, team=team, user=person)
            self.make_offline_pc(person, f"Busy PC {index:02d}")
            ItemUsageDaily.objects.create(
                organization=self.org, user=person, date=DAY, item_type="app", name=f"BusyApp{index % 4}", seconds=120
            )
        self._mark_signed_in(self.org)
        MonitoringPolicy.objects.create(organization=self.org, enabled=False)
        page = self.page(RANGE_QUERY)
        self.assert_at_most_six_widgets(page)
        # Two rows: monitoring off, 25 PCs offline. Every person has a PC, so none is "no PC set up" (UX-219).
        # Unclassified apps are zero here.
        self.assertEqual(_attention_count_text(page), "")


@with_fresh_totals
class HtmlStructureAttacks(AdminDashboardUx56AttackBase):
    def test_structural_tags_are_balanced(self):
        page = self.page()
        checker = _TagBalance()
        checker.feed(page)
        checker.close()
        self.assertEqual(checker.errors, [])
        self.assertEqual(checker.stack, [])

    def test_attention_list_sits_inside_its_details_panel(self):
        self.make_offline_pc(make_user("off-struct@ux56a.test", Role.EMPLOYEE, self.org, "Off Struct"))
        page = self.page()
        section = _attention_section(page)
        details_open = section.index('<details class="attn-details" open>')
        details_close = section.index("</details>")
        list_at = section.index('class="attn-list"')
        self.assertLess(details_open, list_at)
        self.assertLess(list_at, details_close)
        self.assertIn("1 device with status Device offline.", section)

    def test_attention_all_clear_text_sits_inside_its_details_panel(self):
        page = self.page()
        section = _attention_section(page)
        self.assertLess(section.index('<details class="attn-details" open>'), section.index("Nothing needs your attention"))
        self.assertLess(section.index("Nothing needs your attention"), section.index("</details>"))

    def test_element_ids_are_unique_on_the_page(self):
        page = self.page()
        ids = re.findall(r'\sid="([^"]+)"', page)
        duplicates = sorted({value for value in ids if ids.count(value) > 1})
        self.assertEqual(duplicates, [])


@with_fresh_totals
class AttentionCorrectnessAttacks(AdminDashboardUx56AttackBase):
    def test_empty_organization_shows_all_clear_in_the_badge_and_the_list(self):
        page = self.page()
        self.assertEqual(_attention_count_text(page), "All clear")

    def test_active_employee_without_a_pc_is_not_reported_as_all_clear(self):
        # The list has a row for this ("no PC set up"), so the badge must not say "All clear".
        make_user("no-pc@ux56a.test", Role.EMPLOYEE, self.org, "No Pc Person")
        self._mark_signed_in(self.org)
        page = self.page()
        self.assertIn("active person with no PC set up", page)
        self.assertNotEqual(_attention_count_text(page), "All clear")

    def test_unclassified_app_is_not_reported_as_all_clear(self):
        person = make_user("unclass@ux56a.test", Role.EMPLOYEE, self.org, "Unclass Person")
        self._mark_signed_in(self.org)
        # The unclassified count looks back 30 days from today, so the usage is dated today.
        ItemUsageDaily.objects.create(
            organization=self.org, user=person, date=timezone.now().date(), item_type="app",
            name="MysteryApp.exe", seconds=300,
        )
        page = self.page()
        self.assertIn("1 unclassified app or website needs a category.", page)
        self.assertNotEqual(_attention_count_text(page), "All clear")

    def test_monitoring_off_is_an_open_row_and_counted(self):
        MonitoringPolicy.objects.create(organization=self.org, enabled=False)
        page = self.page()
        section = _attention_section(page)
        self.assertIn("Monitoring is turned off, so nothing is being collected.", section)
        self.assertEqual(_attention_count_text(page), "")

    def test_offline_pc_link_points_to_the_offline_pc_list_and_the_employee_table_stays(self):
        person = make_user("inv@ux56a.test", Role.EMPLOYEE, self.org, "Inv Person")
        self.make_offline_pc(person, "Inv PC")
        page = self.page()
        self.assertIn('?connection=offline#employees">Show Device offline</a>', page)
        self.assertEqual(page.count('id="employee-monitoring"'), 1)


class HtmxRefreshAttacks(AdminDashboardUx56AttackBase):
    def employee_section_tag(self, page):
        match = re.search(r'<section[^>]*id="employee-monitoring"[^>]*>', page)
        self.assertIsNotNone(match)
        return match.group(0)

    def test_employee_refresh_selects_an_id_that_exists_once(self):
        page = self.page()
        tag = self.employee_section_tag(page)
        self.assertIn('hx-select="#employee-monitoring"', tag)
        self.assertEqual(page.count('id="employee-monitoring"'), 1)

    def test_employee_refresh_keeps_the_requested_range(self):
        page = self.page(RANGE_QUERY)
        tag = self.employee_section_tag(page)
        self.assertIn(f"start={DAY}", tag)
        self.assertIn(f"end={DAY}", tag)

    def test_employee_refresh_url_is_encoded_for_hostile_group_values(self):
        page = self.page({"group": '"><script>alert(1)</script>'})
        tag = self.employee_section_tag(page)
        self.assertNotIn("<script>", tag)
        self.assertNotIn('"><', tag)
        self.assertNotIn("<script>alert", page)


class RangeAndQueryAttacks(AdminDashboardUx56AttackBase):
    def test_invalid_range_values_do_not_fail_the_page(self):
        for query in (
            {"start": "not-a-date", "end": "also-bad"},
            {"start": "2026-13-45", "end": "2026-02-30"},
            {"start": DAY},
            {"end": DAY},
            {"preset": "<script>alert(1)</script>"},
        ):
            with self.subTest(query=query):
                response = self.get(query)
                self.assertLess(response.status_code, 500)
                self.assertNotIn(b"<script>alert(1)</script>", response.content)

    def test_unknown_group_value_is_not_echoed_raw(self):
        page = self.page({"group": "<img src=x onerror=alert(1)>"})
        self.assertNotIn("<img src=x onerror=alert(1)>", page)
        self.assertNotIn("Showing:", page)


class EscapingAttacks(AdminDashboardUx56AttackBase):
    def test_employee_name_with_markup_is_escaped_on_the_dashboard(self):
        person = make_user("markup@ux56a.test", Role.EMPLOYEE, self.org, "<img src=x onerror=alert(1)>")
        self._mark_signed_in(self.org)
        self.make_offline_pc(person, "Markup PC")
        page = self.page()
        self.assertNotIn("<img src=x onerror=alert(1)>", page)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", page)
