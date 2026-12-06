"""UX-50: the Admin dashboard shows one device figure ("Device status"). The "Device connections" donut is gone."""
import re
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.urls import reverse
from django.utils import timezone as dj_timezone

from analytics.tests.helpers import make_device
from analytics.tests.test_dashboards import DashboardTestCase
from devices.models import PairingRequest


def donut_of(response):
    return response.context["donut"]


class DeviceFigureTests(DashboardTestCase):
    def page(self, user=None):
        return self.get(user or self.admin_a, "dashboard_organization")

    def test_renders_with_zero_devices(self):
        page = self.page()
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Device status")
        self.assertContains(page, "0 registered")
        self.assertEqual((donut_of(page)["online_end"], donut_of(page)["offline_end"]), (0, 0))
        self.assertContains(page, "Screenshot activity")

    def test_renders_with_only_pending_devices(self):
        PairingRequest.objects.create(
            poll_token_hash="x" * 64, device_name="new-pc", os_version="11", agent_version="1",
            organization=self.org_a, expires_at=dj_timezone.now() + timedelta(hours=1),
        )
        page = self.page()
        self.assertEqual(page.status_code, 200)
        self.assertEqual(donut_of(page)["total"], 0)
        self.assertEqual(donut_of(page)["pending"], 1)
        self.assertContains(page, "0 registered")

    def test_figure_matches_registered_online_offline_counts_and_excludes_revoked(self):
        online = make_device(self.e1, "on")
        online.last_seen_at = dj_timezone.now() - timedelta(minutes=1)
        online.save()
        offline = make_device(self.e2, "off")
        offline.last_seen_at = dj_timezone.now() - timedelta(hours=5)
        offline.save()
        revoked = make_device(self.e3, "rev")
        revoked.is_active = False
        revoked.save()
        make_device(self.e_b, "other-org").save()
        page = self.page()
        donut = donut_of(page)
        self.assertEqual((donut["total"], donut["online"], donut["offline"]), (2, 1, 1))
        self.assertEqual((donut["online_end"], donut["offline_end"]), (50, 100))
        self.assertContains(page, "2 registered")
        self.assertContains(page, "1 online, 1 offline of 2 devices")
        self.assertEqual(page.context["command"]["devices"]["offline"], 1)

    def test_attention_list_still_reports_offline_and_error_devices(self):
        offline = make_device(self.e1, "off")
        offline.last_seen_at = dj_timezone.now() - timedelta(hours=5)
        offline.last_error_code = "AGENT_FAILED"
        offline.save()
        page = self.page()
        self.assertContains(page, "1 device reported an error on the last check.")
        self.assertContains(page, reverse("deployment") + "?connection=failed#employees")
        self.assertNotContains(page, "Nothing needs your attention right now.")

    def test_other_organization_devices_and_people_never_appear(self):
        make_device(self.e_b, "secret-pc")
        page = self.page()
        self.assertNotContains(page, "secret-pc")
        self.assertNotContains(page, "Bea Secret")
        self.assertEqual(donut_of(page)["total"], 0)

    def test_manager_and_employee_cannot_open_the_admin_dashboard(self):
        for user in (self.manager1, self.e1):
            self.assertIn(self.page(user).status_code, (302, 403, 404))
            self.assertNotContains(self.page(user), "Device status", status_code=self.page(user).status_code)

    def test_screenshots_section_and_link_render(self):
        page = self.page()
        self.assertContains(page, '<h2 class="section-title" id="analytics-title">Screenshots</h2>', html=False)
        self.assertContains(page, "Screenshot activity")
        self.assertContains(page, reverse("screenshot_list"))
        self.assertNotContains(page, "Devices and screenshots")


class LeftoverReferenceTests(DashboardTestCase):
    def test_no_leftover_references_to_the_removed_chart(self):
        base = Path(settings.BASE_DIR)
        js = (base / "static" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("drawDonut", js)
        self.assertNotIn("data-donut", js)
        self.assertNotIn("[data-donut]", js)
        for path in (base / "templates").rglob("*.html"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("data-donut", text, path.name)
            self.assertNotIn("Device connections", text, path.name)
            self.assertIsNone(re.search(r"data-(online|offline|revoked)=", text), path.name)

    def test_page_output_has_no_removed_chart(self):
        page = self.get(self.admin_a, "dashboard_organization")
        for needle in ("data-donut", "Device connections", "drawDonut"):
            self.assertNotContains(page, needle)
