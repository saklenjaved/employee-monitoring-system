"""The audit log CSV export (UX-41): same rows as the page, every page included, audited, and safe in a spreadsheet."""
import csv
import io
from datetime import datetime, timezone
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog
from audit.services import record_event


def read_csv(response):
    """The CSV body as a list of rows, the header first."""
    return list(csv.reader(io.StringIO(response.content.decode("utf-8"))))


class AuditExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.manager_a = make_user("manager@a.test", Role.MANAGER, cls.org_a)
        cls.employee_a = make_user("e@a.test", Role.EMPLOYEE, cls.org_a)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b)
        cls.super_admin = make_super_admin()
        record_event(cls.admin_a, "user.name_changed", organization=cls.org_a, detail="from 'Ann' to 'Anne'")
        record_event(cls.admin_b, "classification_rule.created", organization=cls.org_b, detail="app rival.exe -> neutral")
        record_event(cls.super_admin, "platform.setting_changed")
        cls.url = reverse("audit_log_export")

    def export(self, user, query=None):
        self.client.force_login(user)
        return self.client.get(self.url, query or {})

    def test_an_admin_downloads_only_their_organizations_entries_as_csv(self):
        response = self.export(self.admin_a)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn('attachment; filename="audit-log.csv"', response["Content-Disposition"])
        self.assertNotContains(response, "rival.exe")
        rows = read_csv(response)
        self.assertEqual(len(rows), 2)  # the header and the one Org A entry

    def test_the_admin_header_has_no_organization_column_and_names_the_zone(self):
        header = read_csv(self.export(self.admin_a))[0]
        self.assertEqual(header[1:], ["User", "Action", "Record", "Detail"])
        self.assertTrue(header[0].startswith("When ("))

    def test_the_super_admin_downloads_every_organization_with_its_name(self):
        rows = read_csv(self.export(self.super_admin))
        self.assertEqual(rows[0][1:4], ["User", "Organization", "Action"])
        self.assertIn("rival.exe", self.export(self.super_admin).content.decode())
        organizations = {row[2] for row in rows[1:]}
        self.assertEqual(organizations, {"Org A", "Org B", "Platform"})

    def test_the_export_holds_the_same_rows_the_filters_show(self):
        matching = read_csv(self.export(self.super_admin, {"q": "rival"}))
        self.assertEqual(len(matching), 2)
        self.assertIn("rival.exe", matching[1][-1])
        self.assertEqual(len(read_csv(self.export(self.admin_a, {"q": "rival"}))), 1)  # header only

    def test_the_export_is_not_limited_to_one_page(self):
        for index in range(30):
            record_event(self.admin_a, "user.name_changed", organization=self.org_a, detail=f"n{index}")
        rows = read_csv(self.export(self.admin_a))
        self.assertEqual(len(rows) - 1, 31)  # 30 new entries plus the one from setup

    def test_a_value_that_starts_like_a_formula_is_written_as_text(self):
        record_event(self.admin_a, "user.name_changed", organization=self.org_a, detail='=HYPERLINK("http://x")')
        rows = read_csv(self.export(self.admin_a))
        details = [row[-1] for row in rows[1:]]
        self.assertIn("'=HYPERLINK(\"http://x\")", details)
        self.assertNotIn('=HYPERLINK("http://x")', details)

    def test_times_are_written_in_the_display_zone_not_utc(self):
        # Audit rows cannot be updated, so the entry is written with its time set through the clock.
        moment = datetime(2026, 11, 19, 9, 15, tzinfo=timezone.utc)
        with mock.patch("django.utils.timezone.now", return_value=moment):
            record_event(self.admin_a, "monitoring.started", organization=self.org_a)
        rows = read_csv(self.export(self.admin_a))
        started = [row for row in rows if row[2] == "Monitoring started"]
        self.assertEqual(started[0][0], "2026-11-19 14:45")  # 09:15 UTC is 14:45 in India

    def test_an_invalid_date_range_is_refused_with_the_reason(self):
        response = self.export(self.admin_a, {"from": "2026-13-45"})
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Enter the dates as YYYY-MM-DD.", status_code=400)

    def test_the_download_is_audited_with_only_the_row_count(self):
        response = self.export(self.admin_a)
        entry = AuditLog.objects.get(action="audit_log.exported")
        self.assertEqual(entry.actor, self.admin_a)
        self.assertEqual(entry.organization, self.org_a)
        self.assertEqual(entry.detail, f"{len(read_csv(response)) - 1} entries")
        self.assertNotIn("Anne", entry.detail)

    def test_a_super_admin_download_is_audited_as_a_platform_entry(self):
        self.export(self.super_admin)
        entry = AuditLog.objects.get(action="audit_log.exported")
        self.assertIsNone(entry.organization)

    def test_managers_and_employees_cannot_download_and_nothing_is_written(self):
        for user in (self.manager_a, self.employee_a):
            with self.subTest(user=user.email):
                self.assertEqual(self.export(user).status_code, 403)
        self.assertFalse(AuditLog.objects.filter(action="audit_log.exported").exists())

    def test_a_signed_out_visitor_is_sent_to_sign_in(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertFalse(AuditLog.objects.filter(action="audit_log.exported").exists())
