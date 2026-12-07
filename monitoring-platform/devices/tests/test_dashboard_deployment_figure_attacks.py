"""UX-116 attacks: try to make the Admin dashboard and the Deployment page print different figures.

Everything is read from the rendered HTML, because that is what the Admin compares.
"""
import re
from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_super_admin, make_user
from devices.models import Device, MonitoringStart
from devices.tests.test_not_connected_filter import make_device
from workforce.services import set_person_active

TILE = re.compile(r'<span class="tile-value">\s*(\d+)\s*</span>\s*<span class="tile-label">([^<]+)</span>')
KPI = re.compile(
    r'<p class="kpi-label">([^<]+)</p>\s*<p class="kpi-value">\s*(\d+)\s*</p>\s*<p class="kpi-context">([^<]*)</p>'
)


def pc(user, *, seen, state="active", started=True, active=True, authorized_for=timedelta(hours=8), org=None):
    """A PC. With started=True it has a confirmed start; `state` is what its agent last reported."""
    now = timezone.now()
    device = make_device(user, last_seen=seen, active=active)
    changes = {"monitoring_state": state}
    if org is not None:
        changes["organization"] = org
    Device.objects.filter(pk=device.pk).update(**changes)
    if started:
        MonitoringStart.objects.create(
            organization=org or user.organization,
            user=user,
            device=device,
            status=MonitoringStart.Status.CONFIRMED,
            expires_at=now + timedelta(hours=1),
            authorized_until=now + authorized_for,
        )
    return device


class FigureTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b)
        cls.ann = make_user("ann@a.test", Role.EMPLOYEE, cls.org_a, "Ann One")
        cls.bob = make_user("bob@a.test", Role.EMPLOYEE, cls.org_a, "Bob Two")

    def dashboard_cards(self, url_name="dashboard_organization", params=None, admin=None):
        """{label: (value, line under it)} from the Admin dashboard."""
        self.client.force_login(admin or self.admin)
        response = self.client.get(reverse(url_name), params or {})
        self.assertEqual(response.status_code, 200)
        return {label: (int(value), context.strip()) for label, value, context in KPI.findall(response.content.decode())}

    def deployment_page(self, params=None, admin=None):
        self.client.force_login(admin or self.admin)
        response = self.client.get(reverse("deployment"), params or {})
        self.assertEqual(response.status_code, 200)
        return response

    def deployment_tiles(self, params=None, admin=None):
        html = self.deployment_page(params, admin).content.decode()
        return {label: int(value) for value, label in TILE.findall(html)}

    def assert_monitoring_active(self, expected):
        self.assertEqual(self.dashboard_cards()["Monitoring active"][0], expected, "Admin dashboard")
        self.assertEqual(self.deployment_tiles()["Monitoring active"], expected, "Deployment")


class LabelTests(FigureTestCase):
    def test_no_label_shared_by_the_two_pages_shows_two_numbers(self):
        pc(self.ann, seen=timezone.now())
        gone = make_user("gone@a.test", Role.EMPLOYEE, self.org_a, "Gil Gone")
        set_person_active(self.admin, gone, False)
        cards = {label: value for label, (value, _) in self.dashboard_cards().items()}
        tiles = self.deployment_tiles()
        shared = set(cards) & set(tiles)
        self.assertEqual(shared, {"Monitoring active"})
        for label in shared:
            self.assertEqual(cards[label], tiles[label], label)
        self.assertEqual(cards["Total employees"], 3)
        self.assertEqual(tiles["Active employees"], 2)
        self.assertNotIn("Total employees", tiles)

    def test_deployment_total_is_the_dashboards_of_n_active_employees(self):
        gone = make_user("gone@a.test", Role.EMPLOYEE, self.org_a, "Gil Gone")
        set_person_active(self.admin, gone, False)
        self.assertEqual(self.dashboard_cards()["Monitoring active"][1], "of 2 active employees")
        self.assertEqual(self.dashboard_cards()["Total employees"], (3, "1 inactive"))
        self.assertEqual(self.deployment_tiles()["Active employees"], 2)

    def test_deactivating_a_monitored_employee_lowers_both_pages(self):
        pc(self.ann, seen=timezone.now())
        pc(self.bob, seen=timezone.now())
        self.assert_monitoring_active(2)
        set_person_active(self.admin, self.bob, False)
        self.assert_monitoring_active(1)
        self.assertEqual(self.deployment_tiles()["Active employees"], 1)

    def test_organization_with_no_employees_shows_zero_on_both_pages(self):
        empty = make_org("Empty")
        admin = make_user("admin@empty.test", Role.ADMIN, empty)
        cards = self.dashboard_cards(admin=admin)
        tiles = self.deployment_tiles(admin=admin)
        self.assertEqual(cards["Total employees"], (0, "0 inactive"))
        self.assertEqual(cards["Monitoring active"], (0, "of 0 active employees"))
        self.assertEqual((tiles["Active employees"], tiles["Monitoring active"]), (0, 0))

    def test_live_refresh_gives_the_same_figure_as_the_deployment_tile(self):
        pc(self.ann, seen=timezone.now())
        self.assertEqual(self.dashboard_cards("dashboard_live")["Monitoring active"], (1, "of 2 active employees"))
        self.assertEqual(self.deployment_tiles()["Monitoring active"], 1)

    def test_setup_progress_step_repeats_the_same_numbers(self):
        pc(self.ann, seen=timezone.now())
        self.assertContains(self.deployment_page(), "Monitoring active (1 of 2)")

    def test_deployment_filters_never_change_the_tiles(self):
        pc(self.ann, seen=timezone.now())
        unfiltered = self.deployment_tiles()
        for params in (
            {"q": "nobody-matches-this"},
            {"install": "waiting"},
            {"connection": "failed"},
            {"connection": "not_connected"},
            {"connection": "offline"},
        ):
            with self.subTest(params=params):
                self.assertEqual(self.deployment_tiles(params), unfiltered)
        self.assertEqual((unfiltered["Active employees"], unfiltered["Monitoring active"]), (2, 1))

    def test_dashboard_range_and_group_filters_do_not_change_the_card(self):
        pc(self.ann, seen=timezone.now())
        for params in ({"preset": "month"}, {"group": "inactive"}, {"group": "active"}):
            with self.subTest(params=params):
                self.assertEqual(self.dashboard_cards(params=params)["Monitoring active"][0], 1)

    def test_card_counts_every_employee_even_past_the_live_table_limit(self):
        pc(self.ann, seen=timezone.now())
        pc(self.bob, seen=timezone.now())
        with mock.patch("analytics.services.LIVE_ROW_LIMIT", 1):
            self.assert_monitoring_active(2)


class WhichPcDecidesTests(FigureTestCase):
    def test_same_last_seen_the_newest_registration_decides_not_collecting(self):
        seen = timezone.now()
        older = pc(self.ann, seen=seen)
        newer = pc(self.ann, seen=seen, started=False)
        Device.objects.filter(pk=older.pk).update(registered_at=seen - timedelta(days=9))
        Device.objects.filter(pk=newer.pk).update(registered_at=seen - timedelta(days=1))
        self.assert_monitoring_active(0)

    def test_same_last_seen_the_newest_registration_decides_collecting(self):
        seen = timezone.now()
        older = pc(self.ann, seen=seen, started=False)
        newer = pc(self.ann, seen=seen)
        Device.objects.filter(pk=older.pk).update(registered_at=seen - timedelta(days=9))
        Device.objects.filter(pk=newer.pk).update(registered_at=seen - timedelta(days=1))
        self.assert_monitoring_active(1)

    def test_a_never_seen_pc_does_not_hide_the_collecting_one(self):
        pc(self.ann, seen=timezone.now())
        pc(self.ann, seen=None, started=False)
        self.assert_monitoring_active(1)

    def test_a_revoked_pc_seen_later_does_not_hide_the_collecting_one(self):
        now = timezone.now()
        pc(self.ann, seen=now - timedelta(seconds=30))
        pc(self.ann, seen=now, started=False, active=False)
        self.assert_monitoring_active(1)

    def test_a_revoked_collecting_pc_is_counted_nowhere(self):
        pc(self.ann, seen=timezone.now(), active=False)
        self.assert_monitoring_active(0)

    def test_paused_agent_is_not_active_on_either_page(self):
        pc(self.ann, seen=timezone.now(), state="paused_hours")
        self.assert_monitoring_active(0)

    def test_run_out_authorization_is_not_active_on_either_page(self):
        pc(self.ann, seen=timezone.now(), authorized_for=timedelta(seconds=-1))
        self.assert_monitoring_active(0)

    def test_collecting_pc_that_also_reports_an_error_gives_one_answer(self):
        device = pc(self.ann, seen=timezone.now())
        Device.objects.filter(pk=device.pk).update(last_error_code="upload_failed")
        self.assert_monitoring_active(1)

    def test_pages_agree_at_the_exact_online_limit_and_one_second_past_it(self):
        now = timezone.now()
        edge = now - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS)
        device = pc(self.ann, seen=edge)
        with mock.patch("django.utils.timezone.now", return_value=now):
            self.assert_monitoring_active(1)
            Device.objects.filter(pk=device.pk).update(last_seen_at=edge - timedelta(seconds=1))
            self.assert_monitoring_active(0)


class ScopeTests(FigureTestCase):
    def test_each_admin_sees_only_their_own_organizations_figures(self):
        pc(self.ann, seen=timezone.now())
        for number in range(3):
            other = make_user(f"e{number}@b.test", Role.EMPLOYEE, self.org_b, f"Bea {number}")
            pc(other, seen=timezone.now())
        self.assert_monitoring_active(1)
        self.assertEqual(self.deployment_tiles()["Active employees"], 2)
        self.assertEqual(self.deployment_tiles(admin=self.admin_b)["Monitoring active"], 3)
        self.assertEqual(self.dashboard_cards(admin=self.admin_b)["Monitoring active"], (3, "of 3 active employees"))

    def test_organization_id_in_the_query_is_ignored(self):
        other = make_user("e@b.test", Role.EMPLOYEE, self.org_b, "Bea Other")
        pc(other, seen=timezone.now())
        params = {"organization_id": str(self.org_b.pk), "organization": str(self.org_b.pk)}
        self.assertEqual(self.deployment_tiles(params)["Monitoring active"], 0)
        self.assertEqual(self.dashboard_cards(params=params)["Monitoring active"][0], 0)
        self.assertEqual(self.dashboard_cards("dashboard_live", params)["Monitoring active"][0], 0)

    def test_a_pc_filed_under_another_organization_is_never_used(self):
        # Ann's record in A, but this newer, collecting PC row belongs to B: neither page of A may use it.
        pc(self.ann, seen=timezone.now(), org=self.org_b)
        self.assert_monitoring_active(0)
        self.assertEqual(self.deployment_tiles()["Agents installed"], 0)

    def test_other_roles_get_no_figures_from_either_page(self):
        pc(self.ann, seen=timezone.now())
        manager = make_user("m@a.test", Role.MANAGER, self.org_a)
        for user in (manager, self.ann, make_super_admin()):
            for url_name in ("dashboard_organization", "dashboard_live", "deployment"):
                with self.subTest(role=user.role, page=url_name):
                    self.client.force_login(user)
                    response = self.client.get(reverse(url_name))
                    self.assertEqual(response.status_code, 403)
                    self.assertNotContains(response, "Monitoring active", status_code=403)

    def test_signed_out_visitor_is_sent_to_sign_in(self):
        self.client.logout()
        for url_name in ("dashboard_organization", "deployment"):
            with self.subTest(page=url_name):
                response = self.client.get(reverse(url_name))
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(reverse("login")))
