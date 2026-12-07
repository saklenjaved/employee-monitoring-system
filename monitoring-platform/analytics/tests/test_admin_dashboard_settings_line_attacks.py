"""UX-53 attacks: the one monitoring line must be true, scoped, read-only and the only way in besides the menu."""
import datetime
import re

from django.urls import reverse

from analytics.tests.helpers import make_device
from analytics.tests.test_dashboards import DashboardTestCase
from audit.models import AuditLog
from monitoring.models import MonitoringPolicy
from screenshots.models import ScreenshotPolicy

DEFAULT_LINE = "Monitoring: On, Mon, Tue, Wed, Thu, Fri 09:00–18:00 (UTC)"


class SettingsLineCase(DashboardTestCase):
    def page(self, user=None, **query):
        response = self.get(user or self.admin_a, "dashboard_organization", **query)
        self.assertEqual(response.status_code, 200)
        return response

    def main(self, response):
        """The page body only, so sidebar links are not counted."""
        found = re.search(r"<main\b.*?</main>", response.content.decode(), re.S)
        self.assertIsNotNone(found)
        return found.group(0)

    def line(self, **query):
        """The text of the link to Monitoring settings in the page body. There must be exactly one."""
        links = re.findall(
            rf'<a href="{reverse("policy_settings")}"[^>]*>(.*?)</a>', self.main(self.page(**query)), re.S
        )
        self.assertEqual(len(links), 1, links)
        return " ".join(links[0].split())

    def set_policy(self, organization, **values):
        MonitoringPolicy.objects.update_or_create(organization=organization, defaults=values)

    def save_through_settings_page(self, **values):
        data = {
            "enabled": "on",
            "days": ["0", "1", "2", "3", "4"],
            "start_time": "09:00",
            "end_time": "18:00",
            "sample_interval_seconds": "30",
            "idle_threshold_seconds": "300",
            "sync_interval_seconds": "60",
            "timezone": "UTC",
        }
        data.update(values)
        self.client.force_login(self.admin_a)
        response = self.client.post(reverse("policy_settings"), data)
        self.assertEqual(response.status_code, 302)


class WhatTheLineSaysTests(SettingsLineCase):
    def test_a_change_saved_on_the_settings_page_shows_on_the_line(self):
        self.save_through_settings_page(
            days=["6", "0"], start_time="07:05", end_time="15:45", timezone="America/New_York"
        )
        self.assertEqual(self.line(), "Monitoring: On, Mon, Sun 07:05–15:45 (America/New_York)")

    def test_unchecking_enabled_on_the_settings_page_turns_the_line_off(self):
        self.save_through_settings_page(enabled="")
        self.assertEqual(self.line(), "Monitoring: Off")

    def test_an_overnight_window_keeps_start_first_and_end_second(self):
        self.save_through_settings_page(days=["4"], start_time="22:00", end_time="06:00")
        self.assertEqual(self.line(), "Monitoring: On, Fri 22:00–06:00 (UTC)")

    def test_midnight_as_start_or_end_is_not_printed_as_blank(self):
        self.save_through_settings_page(days=["5"], start_time="00:00", end_time="23:59")
        self.assertEqual(self.line(), "Monitoring: On, Sat 00:00–23:59 (UTC)")
        self.save_through_settings_page(days=["5"], start_time="12:00", end_time="00:00")
        self.assertEqual(self.line(), "Monitoring: On, Sat 12:00–00:00 (UTC)")

    def test_hours_are_not_converted_into_the_dashboard_display_zone(self):
        # The page renders times in IST. Policy hours are wall-clock times in the policy zone.
        for zone in ("Pacific/Auckland", "Asia/Kolkata", "America/Los_Angeles"):
            with self.subTest(zone=zone):
                self.set_policy(self.org_a, start_time=datetime.time(9, 0), end_time=datetime.time(18, 0), timezone=zone)
                self.assertEqual(self.line(), f"Monitoring: On, Mon, Tue, Wed, Thu, Fri 09:00–18:00 ({zone})")

    def test_all_seven_days_are_listed_in_week_order(self):
        self.set_policy(self.org_a, days=[6, 5, 4, 3, 2, 1, 0])
        self.assertEqual(self.line(), "Monitoring: On, Mon, Tue, Wed, Thu, Fri, Sat, Sun 09:00–18:00 (UTC)")

    def test_a_past_range_or_a_filter_still_shows_the_settings_in_effect_now(self):
        self.set_policy(self.org_a, enabled=False)
        for query in ({"preset": "month"}, {"start": "2020-01-01", "end": "2020-01-01"}, {"group": "nonsense"}):
            with self.subTest(query=query):
                self.assertEqual(self.line(**query), "Monitoring: Off")


class OneDoorTests(SettingsLineCase):
    def test_the_body_has_one_link_to_monitoring_settings_and_none_to_screenshot_settings(self):
        main = self.main(self.page())
        self.assertEqual(main.count(f'href="{reverse("policy_settings")}"'), 1)
        self.assertNotIn(f'href="{reverse("screenshot_settings")}"', main)

    def test_screenshot_settings_values_are_not_copied_onto_the_dashboard(self):
        ScreenshotPolicy.objects.update_or_create(
            organization=self.org_a, defaults={"enabled": True, "interval_seconds": 777, "retention_days": 41}
        )
        main = self.main(self.page())
        for text in ("777 s", "41 days", "Not configured", ">Blur<"):
            self.assertNotIn(text, main)

    def test_the_link_opens_a_page_the_admin_may_use(self):
        self.client.force_login(self.admin_a)
        self.assertEqual(self.client.get(reverse("policy_settings")).status_code, 200)


class TenantAndRoleTests(SettingsLineCase):
    def test_an_organization_without_a_policy_does_not_borrow_another_organizations(self):
        self.set_policy(self.org_b, enabled=False, timezone="Asia/Tokyo")
        MonitoringPolicy.objects.filter(organization=self.org_a).delete()
        self.assertEqual(self.line(), DEFAULT_LINE)

    def test_each_admin_sees_only_their_own_line_whatever_the_query_says(self):
        self.set_policy(self.org_b, days=[6], timezone="Asia/Tokyo")  # saved first, so first() unscoped finds it
        self.set_policy(self.org_a, days=[1], timezone="Europe/Paris")
        query = {"organization": self.org_b.pk, "organization_id": self.org_b.pk, "org": self.org_b.pk}
        self.assertEqual(self.line(**query), "Monitoring: On, Tue 09:00–18:00 (Europe/Paris)")
        self.assertContains(self.page(self.admin_b), "Monitoring: On, Sun 09:00–18:00 (Asia/Tokyo)")

    def test_other_roles_get_403_and_no_settings(self):
        self.set_policy(self.org_a, timezone="Europe/Paris")
        for user in (self.manager1, self.e1, self.super_admin):
            with self.subTest(role=user.role):
                response = self.get(user, "dashboard_organization")
                self.assertNotContains(response, "Europe/Paris", status_code=403)

    def test_anonymous_and_deactivated_admins_are_sent_to_sign_in(self):
        self.assertEqual(self.client.get(reverse("dashboard_organization")).status_code, 302)
        self.admin_a.is_active = False
        self.admin_a.save(update_fields=["is_active"])
        self.assertEqual(self.get(self.admin_a, "dashboard_organization").status_code, 302)

    def test_a_deactivated_organizations_admin_sees_nothing(self):
        self.org_a.is_active = False
        self.org_a.save(update_fields=["is_active"])
        self.assertEqual(self.get(self.admin_a, "dashboard_organization").status_code, 302)


class ReadOnlyTests(SettingsLineCase):
    def test_repeated_views_with_a_connected_pc_create_no_policy_row_for_anyone(self):
        make_device(self.e1)
        MonitoringPolicy.objects.all().delete()
        ScreenshotPolicy.objects.all().delete()
        audit_before = AuditLog.objects.count()
        for query in ({}, {}, {"preset": "week"}):
            self.page(**query)
        self.assertEqual(MonitoringPolicy.objects.count(), 0)
        self.assertEqual(ScreenshotPolicy.objects.count(), 0)
        self.assertEqual(AuditLog.objects.count(), audit_before)

    def test_viewing_does_not_touch_a_saved_policy(self):
        self.set_policy(self.org_a, days=[3, 1], version=7)
        before = MonitoringPolicy.objects.filter(organization=self.org_a).values().get()
        self.page()
        self.assertEqual(MonitoringPolicy.objects.filter(organization=self.org_a).values().get(), before)
