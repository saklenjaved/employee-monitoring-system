"""UX-57, adversarial checks. A tile number, and the list its link opens, must be the same set of records.

The links are always read from the dashboard and followed as printed, so a wrong href fails here.
"""
import re
from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import EndReason, Membership, MembershipStatus, Role, User
from accounts.tests.factories import make_org, make_super_admin, make_user
from devices.models import Device, PairingRequest
from devices.services import revoke_device
from devices.tests.test_dashboard_deployment_figure_attacks import KPI, pc
from devices.tests.test_not_connected_filter import make_device
from workforce.services import set_person_active
from analytics.tests.helpers import with_fresh_totals

# Any anchor: its attributes and its visible text.
ANCHOR = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.S)
ARTICLE = re.compile(r"<article\b.*?</article>", re.S)
PEOPLE_ROW = re.compile(r'<td data-label="Name"><a href="[^"]+">([^<]+)</a>.*?</tr>', re.S)
PC_ROW = re.compile(r'<td data-label="Employee">(?:<a href="[^"]+">)?([^<]+)')
FOOTER_TOTAL = re.compile(r"Showing \d+ to \d+ of (\d+)\.")
TILE_IDS = {
    "Active people": "kpi-employees-link",
    "PCs online": "kpi-online-link",
    "Monitoring active": "kpi-monitored-link",
    "Needs attention": "kpi-attention-link",
}


def attribute(attributes, name):
    found = re.search(rf'\b{name}="([^"]*)"', attributes)
    return found.group(1).replace("&amp;", "&") if found else ""


def anchors(html):
    """[(id, href, text)] for every link in `html`."""
    return [
        (attribute(attrs, "id"), attribute(attrs, "href"), " ".join(re.sub(r"<[^>]+>", "", text).split()))
        for attrs, text in ANCHOR.findall(html)
    ]


class Ux57TestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org_a, "Ada Admin")
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b, "Bea Admin")
        cls.manager = make_user("boss@a.test", Role.MANAGER, cls.org_a, "Mia Manager")
        cls.ann = make_user("ann@a.test", Role.EMPLOYEE, cls.org_a, "Ann One")
        cls.bob = make_user("bob@a.test", Role.EMPLOYEE, cls.org_a, "Bob Two")
        cls.eve = make_user("eve@b.test", Role.EMPLOYEE, cls.org_b, "Eve Elsewhere")

    def page(self, url, admin=None):
        self.client.force_login(admin or self.admin)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        return response.content.decode()

    def numbers(self, admin=None):
        html = self.page(reverse("dashboard_live"), admin)
        return {label: int(value) for label, value, _ in KPI.findall(html)}

    def link(self, link_id, admin=None):
        """The address printed on a tile, without the in-page part."""
        links = {i: href for i, href, _ in anchors(self.page(reverse("dashboard_live"), admin)) if i}
        return links[link_id].split("#")[0]

    def people(self, url, admin=None):
        return PEOPLE_ROW.findall(self.page(url, admin))

    def pc_owners(self, url, admin=None):
        return sorted(name.strip() for name in PC_ROW.findall(self.page(url, admin)))


@with_fresh_totals
class TileMarkupTests(Ux57TestCase):
    def test_each_tile_holds_its_own_link_and_it_goes_to_the_right_place(self):
        expected = {
            "Active people": reverse("person_list") + "?role=employee&status=active",
            "PCs online": reverse("deployment") + "?connection=online#employees",
            "Monitoring active": reverse("person_list") + "?monitoring=active",
            "Needs attention": "#attention-title",
        }
        for url_name in ("dashboard_organization", "dashboard_live"):
            articles = ARTICLE.findall(self.page(reverse(url_name)))
            self.assertEqual(len(articles), 4, url_name)
            found = {}
            for article in articles:
                label = re.search(r'<p class="kpi-label">([^<]+)</p>', article).group(1)
                found[label] = [(i, href) for i, href, _ in anchors(article)]
            self.assertEqual(found, {label: [(TILE_IDS[label], href)] for label, href in expected.items()}, url_name)

    def test_monitoring_active_tile_has_only_the_monitored_link(self):
        make_device(self.ann, last_seen=timezone.now())
        html = self.page(reverse("dashboard_live"))
        tile = next(a for a in ARTICLE.findall(html) if "Monitoring active" in a)

        self.assertEqual([i for i, _, _ in anchors(tile)], ["kpi-monitored-link"])

    def test_link_ids_are_unique_so_focus_survives_the_ten_second_refresh(self):
        make_device(self.ann, last_seen=timezone.now())
        ids = [i for i, _, _ in anchors(self.page(reverse("dashboard_organization"))) if i.startswith("kpi-")]

        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 4)  # UX-288: no second link in Monitoring active

    def test_no_tile_link_shares_its_words_with_a_link_that_goes_elsewhere(self):
        # Everything that can fill the Needs attention list at once.
        make_device(self.ann, last_seen=timezone.now() - timedelta(days=2))
        errored = make_device(self.bob, last_seen=timezone.now())
        Device.objects.filter(pk=errored.pk).update(last_error_code="capture_failed")
        found = anchors(self.page(reverse("dashboard_organization")))

        for link_id, href, text in found:
            if link_id in TILE_IDS.values():
                self.assertTrue(text)
                self.assertEqual({h for _, h, t in found if t == text}, {href}, text)

    def test_old_name_active_devices_is_gone_from_the_page_and_the_refresh(self):
        for url_name in ("dashboard_organization", "dashboard_live"):
            html = self.page(reverse(url_name))
            self.assertNotIn("Active devices", html)
            self.assertIn("PCs online", html)

    def test_links_are_there_when_every_figure_is_zero(self):
        empty = make_org("Empty")
        admin = make_user("admin@empty.test", Role.ADMIN, empty)

        self.assertEqual(
            self.numbers(admin),
            {"Active people": 0, "PCs online": 0, "Monitoring active": 0, "Needs attention": 0},
        )
        self.assertIn("No people match", self.page(self.link("kpi-employees-link", admin), admin))
        self.assertIn("No people match", self.page(self.link("kpi-monitored-link", admin), admin))
        self.assertIn("No PCs match", self.page(self.link("kpi-online-link", admin), admin))


class TenantAndRoleTests(Ux57TestCase):
    def setUp(self):
        pc(self.ann, seen=timezone.now())
        pc(self.eve, seen=timezone.now())
        pc(self.eve, seen=timezone.now())

    def test_each_admin_sees_only_their_own_numbers_and_rows(self):
        for admin, name, pcs in ((self.admin, "Ann One", 1), (self.admin_b, "Eve Elsewhere", 2)):
            numbers = self.numbers(admin)
            self.assertEqual((numbers["PCs online"], numbers["Monitoring active"]), (pcs, 1))
            self.assertEqual(self.people(self.link("kpi-monitored-link", admin), admin), [name])
            self.assertEqual(self.pc_owners(self.link("kpi-online-link", admin), admin), [name] * pcs)

    def test_organization_id_in_the_address_is_ignored(self):
        extra = f"&organization={self.org_b.pk}&organization_id={self.org_b.pk}&user_id={self.eve.pk}"

        self.assertEqual(self.people(reverse("person_list") + "?monitoring=active" + extra), ["Ann One"])
        self.assertEqual(self.pc_owners(reverse("deployment") + "?connection=online" + extra), ["Ann One"])
        self.assertEqual(
            {label: int(v) for label, v, _ in KPI.findall(self.page(reverse("dashboard_live") + "?x=1" + extra))}[
                "PCs online"
            ],
            1,
        )

    def test_search_for_another_organizations_person_finds_nothing(self):
        for url in (reverse("person_list") + "?monitoring=active&q=Eve", reverse("deployment") + "?connection=online&q=Eve"):
            html = self.page(url)
            self.assertNotIn("Eve Elsewhere", html)
            self.assertNotIn("eve@b.test", html)

    def test_pc_left_in_the_old_organization_is_counted_by_the_pc_organization_only(self):
        # A transferred person whose old PC was (wrongly) never revoked. The PC belongs to its own organization.
        User.objects.filter(pk=self.ann.pk).update(organization=self.org_b)

        for admin, owners in ((self.admin, ["Ann One"]), (self.admin_b, ["Eve Elsewhere", "Eve Elsewhere"])):
            self.assertEqual(self.numbers(admin)["PCs online"], len(owners))
            self.assertEqual(self.pc_owners(self.link("kpi-online-link", admin), admin), owners)
        self.assertEqual(self.people(self.link("kpi-monitored-link")), [])

    def test_only_an_admin_gets_the_filtered_lists_and_the_live_tiles(self):
        urls = [
            reverse("person_list") + "?role=employee",
            reverse("person_list") + "?monitoring=active",
            reverse("deployment") + "?connection=online",
            reverse("dashboard_live"),
        ]
        for user in (self.manager, self.ann, make_super_admin()):
            self.client.force_login(user)
            for url in urls:
                response = self.client.get(url)
                self.assertEqual(response.status_code, 403, f"{user.email} {url}")
                self.assertNotIn(b"Ann One</a>", response.content)

    def test_signed_out_visitor_is_sent_to_sign_in(self):
        self.client.logout()
        for url in (reverse("person_list") + "?monitoring=active", reverse("deployment") + "?connection=online"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn("login", response.url)

    def test_deactivated_admin_gets_no_list(self):
        self.client.force_login(self.admin)
        User.objects.filter(pk=self.admin.pk).update(is_active=False)

        response = self.client.get(reverse("person_list") + "?monitoring=active")

        self.assertNotEqual(response.status_code, 200)


class EmployeesTileTests(Ux57TestCase):
    def assert_matches(self, expected):
        url = self.link("kpi-employees-link")
        self.assertEqual(self.numbers()["Active people"], expected)
        self.assertEqual(int(FOOTER_TOTAL.search(self.page(url)).group(1)), expected)
        return url

    def test_pending_and_removed_employees_are_in_neither_the_number_nor_the_list(self):
        pending = make_user("pat@a.test", Role.EMPLOYEE, self.org_a, "Pat Pending")
        gone = make_user("rex@a.test", Role.EMPLOYEE, self.org_a, "Rex Removed")
        Membership.objects.filter(user=pending).update(status=MembershipStatus.PENDING)
        Membership.objects.filter(user=gone).update(status=MembershipStatus.ENDED, end_reason=EndReason.REMOVED)
        User.objects.filter(pk__in=[pending.pk, gone.pk]).update(is_active=False)

        url = self.assert_matches(2)

        self.assertEqual(self.people(url), ["Ann One", "Bob Two"])

    def test_filter_stays_on_page_two(self):
        for n in range(24):  # 26 employees with Ann and Bob
            make_user(f"e{n}@a.test", Role.EMPLOYEE, self.org_a, f"Emp {n:02d}")

        url = self.assert_matches(26)
        next_href = next(href for _, href, text in anchors(self.page(url)) if text == "Next")
        second = self.page(reverse("person_list") + next_href)

        self.assertEqual(FOOTER_TOTAL.search(second).group(1), "26")
        self.assertEqual(len(PEOPLE_ROW.findall(second)), 1)


class PcsOnlineTileTests(Ux57TestCase):
    def assert_online(self, owners):
        url = self.link("kpi-online-link")
        self.assertEqual(self.numbers()["PCs online"], len(owners))
        self.assertEqual(self.pc_owners(url), owners)

    def test_online_window_edge_is_the_same_on_the_tile_and_the_list(self):
        now = timezone.now()
        make_device(self.ann, last_seen=now - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS - 1))
        make_device(self.bob, last_seen=now - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS))
        make_device(self.bob, last_seen=now - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS + 1))

        with mock.patch("django.utils.timezone.now", return_value=now):
            self.assert_online(["Ann One", "Bob Two"])  # exactly at the limit still counts as online everywhere

    def test_pc_waiting_for_approval_is_not_online(self):
        PairingRequest.objects.create(
            poll_token_hash="p" * 64, device_name="new-pc", os_version="11", agent_version="1",
            organization=self.org_a, expires_at=timezone.now() + timedelta(hours=1),
        )

        self.assert_online([])
        self.assertNotIn("new-pc", self.page(self.link("kpi-online-link")))

    def test_revoking_a_pc_takes_it_off_both(self):
        device = make_device(self.ann, last_seen=timezone.now())
        make_device(self.bob, last_seen=timezone.now())
        self.assert_online(["Ann One", "Bob Two"])

        revoke_device(self.admin, device)

        self.assert_online(["Bob Two"])

    def test_deactivating_a_person_takes_their_pc_off_both(self):
        make_device(self.ann, last_seen=timezone.now())

        set_person_active(self.admin, User.objects.get(pk=self.ann.pk), False)

        self.assert_online([])

    def test_search_narrows_the_online_filter_and_the_choice_stays_selected(self):
        make_device(self.ann, last_seen=timezone.now())
        make_device(self.bob, last_seen=timezone.now())

        html = self.page(self.link("kpi-online-link") + "&q=bob")

        self.assertEqual([n.strip() for n in PC_ROW.findall(html)], ["Bob Two"])
        self.assertIn('<option value="online" selected>PC online</option>', html)

    def test_registered_line_counts_the_same_pcs_the_deployment_table_lists(self):
        make_device(self.ann, last_seen=timezone.now())
        make_device(self.bob, last_seen=None)
        make_device(self.bob, last_seen=timezone.now(), active=False)

        context = {label: line for label, _, line in KPI.findall(self.page(reverse("dashboard_live")))}

        self.assertEqual(context["PCs online"].strip(), "of 2 registered PCs")
        self.assertEqual(self.pc_owners(reverse("deployment")), ["Ann One", "Bob Two"])


class MonitoringActiveTileTests(Ux57TestCase):
    def rows(self, url):
        """{name: row html} on the People list."""
        html = self.page(url)
        return {match.group(1): match.group(0) for match in PEOPLE_ROW.finditer(html)}

    def test_every_listed_person_reads_monitoring_active_in_their_row(self):
        now = timezone.now()
        pc(self.ann, seen=now - timedelta(minutes=1))  # collecting
        pc(self.ann, seen=now, state="paused_hours")  # newer, paused
        pc(self.bob, seen=now, authorized_for=timedelta(seconds=-1))  # authorization ran out
        cat = make_user("cat@a.test", Role.EMPLOYEE, self.org_a, "Cat Three")
        pc(cat, seen=now, started=False)  # agent says active, no confirmed start
        dan = make_user("dan@a.test", Role.EMPLOYEE, self.org_a, "Dan Four")
        pc(dan, seen=now, active=False)  # revoked
        pip = make_user("pip@a.test", Role.EMPLOYEE, self.org_a, "Pip Five")
        pc(pip, seen=now, state="paused_hours")  # only paused

        rows = self.rows(self.link("kpi-monitored-link"))

        self.assertEqual(list(rows), ["Ann One"])
        self.assertIn(">Monitoring active</span>", rows["Ann One"])
        self.assertEqual(self.numbers()["Monitoring active"], 1)

    def test_filter_and_total_hold_on_page_two_and_in_the_sort_links(self):
        now = timezone.now()
        for n in range(26):
            pc(make_user(f"m{n}@a.test", Role.EMPLOYEE, self.org_a, f"Mon {n:02d}"), seen=now)
        url = self.link("kpi-monitored-link")
        first = self.page(url)

        self.assertEqual(self.numbers()["Monitoring active"], 26)
        self.assertEqual(FOOTER_TOTAL.search(self.page(url)).group(1), "26")
        paging_and_sorting = [href for _, href, _ in anchors(first) if href.startswith("?")]
        self.assertTrue(paging_and_sorting)
        for href in paging_and_sorting:
            self.assertIn("monitoring=active", href)
        second = self.page(reverse("person_list") + next(h for _, h, t in anchors(first) if t == "Next"))
        self.assertEqual(PEOPLE_ROW.findall(second), ["Mon 25"])

    def test_filter_choice_is_shown_as_selected(self):
        html = self.page(self.link("kpi-monitored-link"))

        self.assertRegex(html, r'<option value="active" selected>Monitoring active</option>')

    def test_deactivated_status_plus_monitoring_filter_lists_nobody(self):
        pc(self.ann, seen=timezone.now())

        self.assertEqual(self.people(reverse("person_list") + "?monitoring=active&status=deactivated"), [])

    def test_hostile_filter_values_do_not_break_or_echo(self):
        for value in ("<script>alert(1)</script>", "ACTIVE", "x" * 5000, "☃", ""):
            self.client.force_login(self.admin)
            response = self.client.get(reverse("person_list"), {"monitoring": value})
            self.assertEqual(response.status_code, 200)
            self.assertNotIn(b"<script>alert(1)", response.content)
            response = self.client.get(reverse("deployment"), {"connection": value})
            self.assertEqual(response.status_code, 200)
            self.assertNotIn(b"<script>alert(1)", response.content)
