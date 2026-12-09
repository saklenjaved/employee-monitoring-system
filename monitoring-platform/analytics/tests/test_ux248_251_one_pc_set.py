"""UX-248 and UX-251, adversarial checks.

"PCs online" means one thing: every ACTIVE PC of the organization (whoever owns it, even a Manager or a deactivated
person) that checked in within DEVICE_ONLINE_SECONDS. Every figure and every list must split that one set.
Revoked PCs are in no figure. Another organization's PCs are in no figure.
"""
import re
from datetime import timedelta

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.services import agent_status, live_status, platform_report
from devices.models import Device
from devices.tests.test_not_connected_filter import make_device

LIMIT = settings.DEVICE_ONLINE_SECONDS
KPI = re.compile(
    r'<p class="kpi-label">([^<]+)</p>\s*<p class="kpi-value">\s*(\d+)\s*</p>(?:\s*<p class="kpi-context">([^<]*)</p>)?'
)
OFFLINE_ROW = re.compile(r"(\d+) devices? (?:disconnected|with status Device offline)")
ERROR_ROW = re.compile(r"(\d+) devices? (?:reported an error on the last check|with status Connection failed)")
PC_ROW = re.compile(r'<td data-label="(?:Employee|Person)">(?:<a href="[^"]+">)?([^<]+)')
ORG_FIGURE = re.compile(r'<td data-label="PCs online">(\d+) of (\d+)</td>')


def ago(seconds):
    return timezone.now() - timedelta(seconds=seconds)


class OnePcSetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org, "Ada Admin")
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.other, "Bea Admin")
        cls.super_admin = make_super_admin("root@p.test")
        cls.ann = make_user("ann@a.test", Role.EMPLOYEE, cls.org, "Ann One")
        cls.bob = make_user("bob@a.test", Role.EMPLOYEE, cls.org, "Bob Two")
        cls.mia = make_user("mia@a.test", Role.MANAGER, cls.org, "Mia Manager")
        cls.gone = make_user("gone@a.test", Role.EMPLOYEE, cls.org, "Gone Person")
        cls.eve = make_user("eve@b.test", Role.EMPLOYEE, cls.other, "Eve Elsewhere")

    def get(self, url_name, user, params=None):
        self.client.force_login(user)
        response = self.client.get(reverse(url_name), params or {})
        self.assertEqual(response.status_code, 200)
        return response

    def tile(self, label="PCs online"):
        html = self.get("dashboard_live", self.admin).content.decode()
        for name, value, context in KPI.findall(html):
            if name == label:
                return int(value), context.strip()
        self.fail(f"no tile {label}")

    def offline_row(self):
        found = OFFLINE_ROW.search(self.get("dashboard_organization", self.admin).content.decode())
        return int(found.group(1)) if found else 0

    def listed(self, connection):
        html = self.get("deployment", self.admin, {"connection": connection}).content.decode()
        return sorted(n.strip() for n in PC_ROW.findall(html))

    def mixed_estate(self):
        """Org A: 2 online (Ann, Manager), 3 offline (Bob never seen, deactivated person, Ann stale).
        Plus a revoked fresh PC and another organization's online PC, which must count nowhere."""
        make_device(self.ann, last_seen=ago(10))
        make_device(self.mia, last_seen=ago(10))
        make_device(self.bob, last_seen=None)
        make_device(self.gone, last_seen=ago(LIMIT * 4))
        make_device(self.ann, last_seen=ago(LIMIT * 2))
        make_device(self.bob, last_seen=ago(10), active=False)
        make_device(self.eve, last_seen=ago(10))
        type(self.gone).objects.filter(pk=self.gone.pk).update(is_active=False)


class OneDefinitionTests(OnePcSetTestCase):
    def test_tile_and_registered_line_count_every_active_pc_of_the_organization(self):
        self.mixed_estate()
        self.assertEqual(self.tile(), (2, "of 5 registered PCs"))

    def test_online_plus_offline_row_equals_registered(self):
        self.mixed_estate()
        online, context = self.tile()
        registered = int(re.search(r"of (\d+)", context).group(1))
        self.assertEqual(online + self.offline_row(), registered)
        self.assertEqual(self.offline_row(), 3)

    def test_manager_pc_online_is_counted_in_the_tile(self):
        make_device(self.mia, last_seen=ago(5))
        self.assertEqual(self.tile(), (1, "of 1 registered PCs"))

    def test_deactivated_owner_pc_is_in_the_tile_not_hidden(self):
        make_device(self.gone, last_seen=ago(5))
        type(self.gone).objects.filter(pk=self.gone.pk).update(is_active=False)
        self.assertEqual(self.tile(), (1, "of 1 registered PCs"))

    def test_deactivated_owner_offline_pc_is_in_the_offline_row(self):
        make_device(self.gone, last_seen=ago(LIMIT * 3))
        type(self.gone).objects.filter(pk=self.gone.pk).update(is_active=False)
        self.assertEqual(self.offline_row(), 1)
        self.assertEqual(self.tile(), (0, "of 1 registered PCs"))

    def test_never_seen_pc_is_offline_and_registered_never_online(self):
        make_device(self.ann, last_seen=None)
        self.assertEqual(self.tile(), (0, "of 1 registered PCs"))
        self.assertEqual(self.offline_row(), 1)

    def test_revoked_pc_is_in_no_figure_even_when_fresh(self):
        make_device(self.ann, last_seen=ago(1), active=False)
        make_device(self.bob, last_seen=ago(LIMIT * 3), active=False)
        self.assertEqual(self.tile(), (0, "of 0 registered PCs"))
        self.assertEqual(self.offline_row(), 0)
        self.assertEqual(self.listed("online"), [])
        self.assertEqual(self.listed("offline"), [])

    def test_errored_pc_that_checks_in_is_online_and_in_the_error_row_too(self):
        pc = make_device(self.ann, last_seen=ago(5))
        Device.objects.filter(pk=pc.pk).update(last_error_code="capture_failed")
        self.assertEqual(self.tile(), (1, "of 1 registered PCs"))
        html = self.get("dashboard_organization", self.admin).content.decode()
        self.assertEqual(int(ERROR_ROW.search(html).group(1)), 1)
        self.assertEqual(self.listed("online"), ["Ann One"])
        self.assertEqual(self.listed("failed"), ["Ann One"])

    def test_errored_pc_that_is_silent_is_offline_and_registered(self):
        pc = make_device(self.ann, last_seen=ago(LIMIT * 3))
        Device.objects.filter(pk=pc.pk).update(last_error_code="capture_failed")
        self.assertEqual(self.tile(), (0, "of 1 registered PCs"))
        self.assertEqual(self.offline_row(), 1)

    def test_other_organization_pcs_never_change_the_tile(self):
        for _ in range(3):
            make_device(self.eve, last_seen=ago(1))
        self.assertEqual(self.tile(), (0, "of 0 registered PCs"))
        self.assertEqual(self.listed("online"), [])

    def test_other_admin_sees_only_own_organization(self):
        self.mixed_estate()
        self.client.force_login(self.admin_b)
        html = self.client.get(reverse("dashboard_live")).content.decode()
        values = {n: (int(v), c.strip()) for n, v, c in KPI.findall(html)}
        self.assertEqual(values["PCs online"], (1, "of 1 registered PCs"))

    def test_agent_status_and_live_status_agree(self):
        self.mixed_estate()
        agents = agent_status(self.org)
        live = live_status(self.admin)
        self.assertEqual(live["online_count"], agents["online"])
        self.assertEqual(live["registered_count"], agents["online"] + agents["offline"])
        self.assertEqual((agents["online"], agents["offline"], agents["revoked"]), (2, 3, 1))


class DeploymentListTests(OnePcSetTestCase):
    def test_online_list_holds_every_online_pc_including_manager_and_errored(self):
        self.mixed_estate()
        errored = make_device(self.bob, last_seen=ago(20))
        Device.objects.filter(pk=errored.pk).update(last_error_code="x")
        self.assertEqual(self.listed("online"), ["Ann One", "Bob Two", "Mia Manager"])

    def test_online_list_length_equals_tile_number(self):
        self.mixed_estate()
        self.assertEqual(len(self.listed("online")), self.tile()[0])

    def test_offline_list_length_equals_offline_row_and_online_plus_offline_is_registered(self):
        self.mixed_estate()
        self.assertEqual(len(self.listed("offline")), self.offline_row())
        online, context = self.tile()
        self.assertEqual(online + len(self.listed("offline")), int(re.search(r"of (\d+)", context).group(1)))

    def test_online_and_offline_lists_share_no_pc(self):
        self.mixed_estate()
        html_on = self.get("deployment", self.admin, {"connection": "online"}).content.decode()
        html_off = self.get("deployment", self.admin, {"connection": "offline"}).content.decode()
        self.assertNotIn("Gone Person", html_on)
        self.assertNotIn("Mia Manager", html_off)

    def test_online_list_search_keeps_other_organization_out(self):
        self.mixed_estate()
        html = self.get("deployment", self.admin, {"connection": "online", "q": "Eve"}).content.decode()
        self.assertNotIn("Eve Elsewhere", html)

    def test_online_list_of_another_admin_does_not_show_org_a_pcs(self):
        self.mixed_estate()
        html = self.get("deployment", self.admin_b, {"connection": "online"}).content.decode()
        for name in ("Ann One", "Mia Manager", "Bob Two"):
            self.assertNotIn(name, html)
        self.assertIn("Eve Elsewhere", html)

    def test_organization_id_in_query_is_ignored_for_online_list(self):
        self.mixed_estate()
        html = self.get(
            "deployment", self.admin, {"connection": "online", "organization": self.other.pk, "organization_id": self.other.pk}
        ).content.decode()
        self.assertNotIn("Eve Elsewhere", html)
        self.assertIn("Ann One", html)

    def test_dashboard_online_link_opens_the_online_list(self):
        make_device(self.ann, last_seen=ago(5))
        html = self.get("dashboard_live", self.admin).content.decode()
        self.assertIn(reverse("deployment") + "?connection=online#employees", html)


class BoundaryTests(OnePcSetTestCase):
    def test_is_online_exactly_at_the_limit_is_online(self):
        from unittest import mock

        now = timezone.now()
        pc = make_device(self.ann, last_seen=now - timedelta(seconds=LIMIT))
        with mock.patch("devices.models.timezone.now", return_value=now):
            self.assertTrue(pc.is_online)

    def test_is_online_one_second_past_the_limit_is_offline(self):
        from unittest import mock

        now = timezone.now()
        pc = make_device(self.ann, last_seen=now - timedelta(seconds=LIMIT + 1))
        with mock.patch("devices.models.timezone.now", return_value=now):
            self.assertFalse(pc.is_online)

    def test_is_online_one_second_inside_the_limit_is_online(self):
        from unittest import mock

        now = timezone.now()
        pc = make_device(self.ann, last_seen=now - timedelta(seconds=LIMIT - 1))
        with mock.patch("devices.models.timezone.now", return_value=now):
            self.assertTrue(pc.is_online)

    def test_is_online_never_seen_is_offline(self):
        self.assertFalse(make_device(self.ann, last_seen=None).is_online)

    def test_is_online_future_last_seen_does_not_crash(self):
        self.assertTrue(make_device(self.ann, last_seen=ago(-60)).is_online)

    def test_queries_and_property_agree_at_the_exact_limit(self):
        """A PC seen exactly LIMIT seconds ago is online for the property, the tile and the list alike."""
        from unittest import mock

        now = timezone.now()
        pc = make_device(self.ann, last_seen=now - timedelta(seconds=LIMIT))
        with mock.patch("django.utils.timezone.now", return_value=now):
            self.assertTrue(Device.objects.get(pk=pc.pk).is_online)
            agents = agent_status(self.org)
            self.assertEqual((agents["online"], agents["offline"]), (1, 0))
            self.assertEqual(live_status(self.admin)["online_count"], 1)
            self.assertEqual(platform_report(self.super_admin)["online_count"], 1)

    def test_queries_and_property_agree_one_second_past_the_limit(self):
        from unittest import mock

        now = timezone.now()
        pc = make_device(self.ann, last_seen=now - timedelta(seconds=LIMIT + 1))
        with mock.patch("django.utils.timezone.now", return_value=now):
            self.assertFalse(Device.objects.get(pk=pc.pk).is_online)
            agents = agent_status(self.org)
            self.assertEqual((agents["online"], agents["offline"]), (0, 1))
            self.assertEqual(platform_report(self.super_admin)["online_count"], 0)


class SuperAdminTests(OnePcSetTestCase):
    def test_platform_report_uses_the_same_set_as_the_admin_tile(self):
        self.mixed_estate()
        report = platform_report(self.super_admin)
        by_name = {o.name: o for o in report["organizations"]}
        admin_online, context = self.tile()
        self.assertEqual(by_name["Org A"].online_count, admin_online)
        self.assertEqual(by_name["Org A"].device_count, int(re.search(r"of (\d+)", context).group(1)))
        self.assertEqual((by_name["Org B"].online_count, by_name["Org B"].device_count), (1, 1))
        self.assertEqual((report["online_count"], report["device_count"]), (3, 6))

    def test_organizations_list_shows_the_same_figure_as_the_admin_tile(self):
        self.mixed_estate()
        html = self.get("organization_list", self.super_admin).content.decode()
        self.assertEqual(ORG_FIGURE.findall(html), [("2", "5"), ("1", "1")])

    def test_organization_detail_figures_match_the_admin_tile(self):
        self.mixed_estate()
        self.client.force_login(self.super_admin)
        response = self.client.get(reverse("organization_detail", args=[self.org.pk]))
        self.assertEqual(response.context["figures"]["online_count"], 2)
        self.assertEqual(response.context["figures"]["device_count"], 5)

    def test_super_admin_dashboard_tile_reads_online_of_registered(self):
        self.mixed_estate()
        html = self.get("dashboard_platform", self.super_admin).content.decode()
        self.assertRegex(html, r"3 of 6\s*</span>\s*<span class=\"tile-label\">PCs online")

    def test_super_admin_counts_manager_and_deactivated_owner_pcs(self):
        make_device(self.mia, last_seen=ago(5))
        make_device(self.gone, last_seen=ago(5))
        type(self.gone).objects.filter(pk=self.gone.pk).update(is_active=False)
        self.assertEqual(platform_report(self.super_admin)["online_count"], 2)

    def test_revoked_pc_is_not_counted_by_super_admin(self):
        make_device(self.ann, last_seen=ago(5), active=False)
        report = platform_report(self.super_admin)
        self.assertEqual((report["online_count"], report["device_count"]), (0, 0))

    def test_admin_cannot_open_platform_dashboard_or_organizations_list(self):
        self.client.force_login(self.admin)
        for name in ("dashboard_platform", "organization_list"):
            self.assertIn(self.client.get(reverse(name)).status_code, (302, 403, 404))
