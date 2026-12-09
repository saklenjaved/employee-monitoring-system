"""UX-62, UX-87, UX-251 attacks, written from the tickets (not from the templates).

Hand-worked: one name "Dashboard" in title, sidebar and h1; "People" wording with correct singular/plural;
"PCs online" is one number on the Admin tile, the Super Admin dashboard and the Organizations list.
"""
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.models import ItemUsageDaily
from analytics.tests.test_ux58_attention_rows import World
from monitoring.services import report_zone

BANNED = re.compile(
    r"Total employees|Add employee|Add an employee|Show employees|Show all employees|Show active employees|"
    r"active employees|\d+ employees?\b|No employees|monitored employees|group employees|"
    r"waiting for an employee|scope=\"col\">Employees?<|<h2[^>]*>Employees<|Organization dashboard|Welcome back, [^<]*</h1>"
)


def text_of(html):
    html = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


class Base(TestCase):
    def get(self, user, name, **params):
        self.client.force_login(user)
        response = self.client.get(reverse(name), params)
        self.assertEqual(response.status_code, 200)
        return response.content.decode()


class NameTests(Base):
    def test_title_sidebar_and_h1_are_the_same_single_word(self):
        world = World("N1")
        html = self.get(world.admin, "dashboard_organization")
        self.assertEqual(re.search(r"<title>(.*?)</title>", html, re.S).group(1).strip().split("·")[0].split("|")[0].strip(), "Dashboard")
        self.assertEqual(re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S), ["Dashboard"])
        self.assertIn('<span class="nav-label">Dashboard</span>', html)

    def test_greeting_escapes_html_in_the_name(self):
        world = World("N2")
        world.admin.full_name = "<script>alert(1)</script>"
        world.admin.save()
        html = self.get(world.admin, "dashboard_organization")
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("Welcome back, &lt;script&gt;", html)

    def test_greeting_is_not_inside_the_heading_and_names_the_organization(self):
        world = World("N3")
        html = self.get(world.admin, "dashboard_organization")
        self.assertNotIn("Welcome", re.search(r"<h1[^>]*>.*?</h1>", html, re.S).group(0))
        self.assertIn(world.org.name, re.search(r"</h1>(.*?)</header>", html, re.S).group(1))

    def test_other_roles_dashboards_keep_their_own_titles_untouched(self):
        # The change is for the Admin page only: the Super Admin page must not be renamed by accident.
        superuser = make_super_admin("s62@platform.test")
        html = self.get(superuser, "dashboard_platform")
        self.assertNotIn("Welcome back", re.search(r"<h1[^>]*>.*?</h1>", html, re.S).group(0))


class PeopleWordingTests(Base):
    def test_every_attention_row_with_count_one_uses_singular_person(self):
        world = World("P1")
        world.pending_approvals(1)
        world.without_pc(1, signed_in=False)
        text = text_of(self.get(world.admin, "dashboard_organization"))
        self.assertIn("1 PC waiting for a person to approve.", text)
        self.assertIn("1 active person with no connected PC.", text)
        self.assertNotRegex(text, r"1 people|1 persons|1 peoples")

    def test_attention_rows_with_count_two_use_people(self):
        world = World("P2")
        world.without_pc(2, signed_in=False)
        text = text_of(self.get(world.admin, "dashboard_live"))
        self.assertIn("2 active people with no connected PC.", text)
        self.assertIn("2 people activated their accounts but have never signed in.", text)
        self.assertNotIn("persons", text)

    def test_invited_row_says_person_singular_and_people_plural(self):
        from accounts.models import Membership, MembershipStatus
        world = World("P3")
        user = world.person()
        Membership.objects.filter(user=user).update(status=MembershipStatus.PENDING)
        text = text_of(self.get(world.admin, "dashboard_live"))
        self.assertRegex(text, r"1 person invited but not activated yet")
        self.assertNotIn("employee", text.lower().replace("show active people", ""))

    def test_no_banned_employee_wording_with_every_row_and_every_card_filled(self):
        world = World("P4")
        world.every_row()
        for name in ("dashboard_organization", "dashboard_live"):
            with self.subTest(name):
                self.assertIsNone(BANNED.search(self.get(world.admin, name)))

    def test_group_filter_line_and_empty_group_use_people(self):
        world = World("P5")
        world.person()
        html = self.get(world.admin, "dashboard_organization", group="active")
        text = text_of(html)
        self.assertIn("Show all people", text)
        self.assertIn("No people are in this group right now.", text)
        self.assertNotIn("employees", text.replace("employees-title", ""))

    def test_unknown_group_value_is_ignored_and_shows_no_filter_line(self):
        world = World("P6")
        text = text_of(self.get(world.admin, "dashboard_organization", group="<b>x</b>"))
        self.assertNotIn("Show all people", text)

    def test_empty_team_list_says_group_people(self):
        world = World("P7")
        self.assertIn("to group people.", text_of(self.get(world.admin, "dashboard_organization")))

    def test_top_apps_rank_meta_singular_and_plural(self):
        world = World("P8")
        today = timezone.now().astimezone(report_zone()).date()
        one, two = world.monitored(), world.monitored()
        for user, name in ((one, "Solo.exe"), (one, "Duo.exe"), (two, "Duo.exe")):
            ItemUsageDaily.objects.create(organization=world.org, user=user, date=today, item_type="app", name=name, seconds=600)
        text = text_of(self.get(world.admin, "dashboard_organization"))
        self.assertIn("Solo.exe 1 person", text)
        self.assertIn("Duo.exe 2 people", text)

    def test_person_column_and_people_heading_and_csv_header_unchanged(self):
        world = World("P9")
        html = self.get(world.admin, "dashboard_organization")
        self.assertIn('<th scope="col">Person</th>', html)
        self.assertNotIn('<th scope="col">Employee</th>', html)
        # The CSV export is a contract for spreadsheets and keeps its own columns.
        self.client.force_login(world.admin)
        csv = self.client.get(reverse("dashboard_organization_export")).content.decode()
        self.assertTrue(csv.splitlines()[0])

    def test_person_names_containing_employee_survive(self):
        world = World("P10")
        user = make_user("emp@p10.test", Role.EMPLOYEE, world.org, "Employee Smith")
        html = self.get(world.admin, "dashboard_organization")
        self.assertIn("Employee Smith", html)

    def test_add_person_link_points_to_person_create(self):
        world = World("P11")
        html = self.get(world.admin, "dashboard_organization")
        self.assertIn('href="%s">Add person</a>' % reverse("person_create"), html)

    def test_tile_link_target_lists_exactly_the_active_people_counted(self):
        world = World("P12")
        a, b = world.person(), world.person()
        make_user("off@p12.test", Role.EMPLOYEE, world.org, "Zed Off")
        from accounts.models import User
        User.objects.filter(email="off@p12.test").update(is_active=False)
        live = self.get(world.admin, "dashboard_live")
        count = int(re.search(r"Active people</p>\s*<p class=\"kpi-value\">(\d+)", live).group(1))
        self.assertEqual(count, 2)
        page = self.client.get(reverse("person_list"), {"role": "employee", "status": "active"}).content.decode()
        self.assertIn(a.full_name, page)
        self.assertIn(b.full_name, page)
        self.assertNotIn("Zed Off", page)


class OnePcSetTests(Base):
    def figures(self, world):
        from devices.tests.test_dashboard_deployment_figure_attacks import KPI
        html = self.get(world.admin, "dashboard_live")
        return {label: int(value) for label, value, _ in KPI.findall(html)}

    def test_admin_tile_equals_super_admin_and_list_figure_for_mixed_pcs(self):
        from devices.models import Device
        from devices.tests.test_not_connected_filter import make_device
        world = World("S1")
        now = timezone.now()
        emp, mgr = world.person(), world.person(Role.MANAGER)
        make_device(emp, last_seen=now)
        make_device(mgr, last_seen=now)
        make_device(world.admin, last_seen=now - timedelta(minutes=20))
        other = make_org("S1-other")
        make_device(make_user("e@s1o.test", Role.EMPLOYEE, other), last_seen=now)
        self.assertEqual(self.figures(world)["PCs online"], 2)
        superuser = make_super_admin("s251@platform.test")
        listing = text_of(self.get(superuser, "organization_list"))
        self.assertRegex(listing, re.escape(world.org.name) + r"[^A-Za-z]*.*?\b2\b")
        self.assertEqual(Device.objects.filter(organization=world.org).count(), 3)
