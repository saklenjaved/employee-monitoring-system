"""UX-57: every Admin dashboard tile links to a list, and the list holds exactly what the tile counts.

Each test follows the link that is printed on the tile, then counts the names on the page it opens.
"""
import re
from datetime import timedelta

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from analytics.services import live_status
from devices.models import Device
from devices.tests.test_dashboard_deployment_figure_attacks import KPI, pc
from devices.tests.test_not_connected_filter import make_device

TILE_LINK = re.compile(r'<a class="kpi-link" id="(kpi-[a-z]+-link)" href="([^"]+)"')
PEOPLE_NAME = re.compile(r'<td data-label="Name"><a href="[^"]+">([^<]+)</a>')
PC_OWNER = re.compile(r'<td data-label="Employee">(?:<a href="[^"]+">)?([^<]+)')


class TileLinkTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.manager = make_user("boss@a.test", Role.MANAGER, cls.org_a, "Mia Manager")
        cls.ann = make_user("ann@a.test", Role.EMPLOYEE, cls.org_a, "Ann One")
        cls.bob = make_user("bob@a.test", Role.EMPLOYEE, cls.org_a, "Bob Two")
        cls.gil = make_user("gil@a.test", Role.EMPLOYEE, cls.org_a, "Gil Gone")
        User.objects.filter(pk=cls.gil.pk).update(is_active=False)
        cls.eve = make_user("eve@b.test", Role.EMPLOYEE, cls.org_b, "Eve Elsewhere")

    def tiles(self, url_name="dashboard_live"):
        """({label: number}, {link id: href}) as the Admin sees them."""
        self.client.force_login(self.admin)
        html = self.client.get(reverse(url_name)).content.decode()
        numbers = {label: int(value) for label, value, _ in KPI.findall(html)}
        return numbers, dict(TILE_LINK.findall(html))

    def follow(self, link_id, pattern):
        """The names on the page the tile link opens."""
        _, links = self.tiles()
        response = self.client.get(links[link_id].split("#")[0])
        self.assertEqual(response.status_code, 200)
        return [name.strip() for name in pattern.findall(response.content.decode())]


class EmployeesTileTests(TileLinkTestCase):
    def test_list_has_every_employee_the_tile_counts_and_nobody_else(self):
        names = self.follow("kpi-employees-link", PEOPLE_NAME)

        self.assertEqual(sorted(names), ["Ann One", "Bob Two"])  # UX-289: Gil is deactivated
        self.assertEqual(self.tiles()[0]["Active people"], 2)


class PcsOnlineTileTests(TileLinkTestCase):
    def assert_online(self, expected_owners):
        self.assertEqual(sorted(self.follow("kpi-online-link", PC_OWNER)), expected_owners)
        self.assertEqual(self.tiles()[0]["PCs online"], len(expected_owners))

    def test_offline_never_seen_revoked_and_other_organization_pcs_are_left_out(self):
        now = timezone.now()
        make_device(self.ann, last_seen=now)
        make_device(self.bob, last_seen=now - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS + 60))
        make_device(self.bob, last_seen=None)
        make_device(self.bob, last_seen=now, active=False)
        make_device(self.eve, last_seen=now)

        self.assert_online(["Ann One"])

    def test_pcs_of_a_manager_and_of_a_deactivated_employee_are_in_tile_and_list(self):
        # UX-248: one set of PCs (every active PC of the organization) for the tile, the row and the lists.
        make_device(self.manager, last_seen=timezone.now())
        make_device(self.gil, last_seen=timezone.now())

        self.assert_online(["Gil Gone", "Mia Manager"])

    def test_tile_and_disconnected_row_split_the_same_pcs(self):
        # UX-248: a Manager's offline PC must show in "of N registered" and in the disconnected row alike.
        now = timezone.now()
        make_device(self.ann, last_seen=now)
        make_device(self.manager, last_seen=now - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS + 60))
        make_device(self.bob, last_seen=None)

        live = live_status(self.admin)

        self.assertEqual(live["online_count"], 1)
        self.assertEqual(live["registered_count"], 3)
        self.assertEqual(live["agents"]["offline"], live["registered_count"] - live["online_count"])

    def test_online_pc_with_an_agent_error_is_counted_and_listed(self):
        device = make_device(self.ann, last_seen=timezone.now())
        Device.objects.filter(pk=device.pk).update(last_error_code="capture_failed")

        self.assert_online(["Ann One"])

    def test_two_online_pcs_of_one_person_are_two(self):
        make_device(self.ann, last_seen=timezone.now())
        make_device(self.ann, last_seen=timezone.now())

        self.assert_online(["Ann One", "Ann One"])


class MonitoringActiveTileTests(TileLinkTestCase):
    def assert_monitored(self, expected):
        self.assertEqual(sorted(self.follow("kpi-monitored-link", PEOPLE_NAME)), expected)
        self.assertEqual(self.tiles()[0]["Monitoring active"], len(expected))

    def test_paused_not_started_offline_deactivated_and_other_organization_are_left_out(self):
        now = timezone.now()
        pc(self.ann, seen=now)
        pc(self.bob, seen=now, state="paused_hours")
        pc(self.bob, seen=now, started=False)
        pc(self.bob, seen=now - timedelta(days=1))
        pc(self.gil, seen=now)
        pc(self.eve, seen=now)

        self.assert_monitored(["Ann One"])

    def test_person_with_a_second_idle_pc_is_listed_once(self):
        pc(self.ann, seen=timezone.now() - timedelta(minutes=1))
        pc(self.ann, seen=timezone.now(), started=False)

        self.assert_monitored(["Ann One"])

    def test_nobody_monitored_gives_an_empty_list_not_everybody(self):
        self.assert_monitored([])

    def test_unknown_filter_value_is_ignored(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("person_list"), {"monitoring": "x' OR 1=1"})

        self.assertEqual(len(PEOPLE_NAME.findall(response.content.decode())), 4)

    def test_filter_cannot_widen_a_role_filter(self):
        pc(self.ann, seen=timezone.now())
        self.client.force_login(self.admin)

        response = self.client.get(reverse("person_list"), {"monitoring": "active", "role": "manager"})

        self.assertEqual(PEOPLE_NAME.findall(response.content.decode()), [])


class LinkPlacementTests(TileLinkTestCase):
    def test_every_tile_has_a_link_on_the_page_and_on_the_live_refresh(self):
        expected = {"kpi-employees-link", "kpi-online-link", "kpi-monitored-link", "kpi-attention-link"}

        for url_name in ("dashboard_organization", "dashboard_live"):
            self.assertEqual(set(self.tiles(url_name)[1]), expected, url_name)

    def test_attention_link_points_at_something_on_the_dashboard(self):
        links = self.tiles()[1]
        page = self.client.get(reverse("dashboard_organization")).content.decode()

        self.assertEqual(links["kpi-attention-link"], "#attention-title")
        self.assertIn('id="attention-title"', page)

    def test_other_roles_cannot_open_the_filtered_lists(self):
        urls = [reverse("person_list") + "?monitoring=active", reverse("deployment") + "?connection=online"]
        for user in (self.manager, self.ann):
            self.client.force_login(user)
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, 403, f"{user.email} {url}")
