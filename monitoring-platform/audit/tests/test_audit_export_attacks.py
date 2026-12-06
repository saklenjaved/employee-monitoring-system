"""Attacks on the audit log CSV export and the removed Status column (UX-41)."""
import csv
import io

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog
from audit.services import record_event


def read_csv(response):
    return list(csv.reader(io.StringIO(response.content.decode("utf-8"))))


class AuditExportAttackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b)
        cls.super_admin = make_super_admin()
        cls.url = reverse("audit_log_export")
        record_event(cls.admin_a, "user.name_changed", organization=cls.org_a, detail="a-secret-note")
        record_event(cls.admin_b, "user.name_changed", organization=cls.org_b, detail="b-secret-note")
        record_event(cls.super_admin, "platform.setting_changed", detail="platform-note")

    def get(self, user, query=None):
        self.client.force_login(user)
        return self.client.get(self.url, query or {})

    # --- tenant and role ---
    def test_admin_cannot_reach_another_org_by_organization_param(self):
        response = self.get(self.admin_a, {"organization": self.org_b.pk})
        body = response.content.decode()
        self.assertNotIn("b-secret-note", body)
        self.assertNotIn("Org B", body)
        self.assertNotIn("admin@b.test", body)

    def test_admin_cannot_reach_platform_entries_with_organization_param_empty_or_zero(self):
        for value in ("", "0", "-1", "null", "all"):
            with self.subTest(value=value):
                body = self.get(self.admin_a, {"organization": value}).content.decode()
                self.assertNotIn("b-secret-note", body)
                self.assertNotIn("platform-note", body)

    def test_admin_ignores_organization_id_and_employee_id_params(self):
        body = self.get(self.admin_a, {"organization_id": self.org_b.pk, "org": self.org_b.pk, "employee_id": 1}).content.decode()
        self.assertNotIn("b-secret-note", body)
        self.assertIn("a-secret-note", body)

    def test_admin_search_cannot_match_other_org_entries(self):
        rows = read_csv(self.get(self.admin_a, {"q": "b-secret-note"}))
        self.assertEqual(len(rows), 1)  # header only

    def test_deactivated_admin_cannot_download(self):
        self.admin_a.is_active = False
        self.admin_a.save()
        self.client.force_login(self.admin_a)
        response = self.client.get(self.url)
        self.assertNotEqual(response.status_code, 200)
        self.assertFalse(AuditLog.objects.filter(action="audit_log.exported").exists())

    def test_super_admin_filter_by_organization_returns_only_that_org(self):
        rows = read_csv(self.get(self.super_admin, {"organization": self.org_a.pk}))
        self.assertEqual({row[2] for row in rows[1:]}, {"Org A"})

    def test_super_admin_garbage_organization_param_does_not_crash(self):
        for value in ("abc", "99999999999999999999", "1 OR 1=1", "'; DROP TABLE x;--"):
            with self.subTest(value=value):
                self.assertIn(self.get(self.super_admin, {"organization": value}).status_code, (200, 400))

    def test_post_is_not_allowed_or_changes_nothing(self):
        self.client.force_login(self.admin_a)
        before = AuditLog.objects.count()
        response = self.client.post(self.url)
        # Either refused or treated as a read; a POST must not delete or edit anything.
        self.assertGreaterEqual(AuditLog.objects.count(), before)
        self.assertIn(response.status_code, (200, 302, 403, 405))

    # --- format and injection ---
    def test_formula_prefixes_are_neutralised_in_every_text_column(self):
        for prefix in ("=", "+", "-", "@", "\t", "\r"):
            record_event(self.admin_a, "user.name_changed", organization=self.org_a, detail=f"{prefix}cmd|' /C calc'!A0")
        rows = read_csv(self.get(self.admin_a))
        for row in rows[1:]:
            for cell in row:
                self.assertFalse(cell[:1] in ("=", "+", "-", "@", "\t", "\r"), repr(cell))

    def test_formula_in_actor_email_is_neutralised(self):
        evil = make_user("=cmd@a.test", Role.EMPLOYEE, self.org_a)
        record_event(evil, "user.name_changed", organization=self.org_a, detail="x")
        rows = read_csv(self.get(self.admin_a))
        users = [row[1] for row in rows[1:]]
        self.assertIn("'=cmd@a.test", users)
        self.assertNotIn("=cmd@a.test", users)

    def test_formula_in_organization_name_is_neutralised_for_super_admin(self):
        evil_org = make_org("=SUM(1+1)")
        record_event(self.super_admin, "organization.created", organization=evil_org)
        rows = read_csv(self.get(self.super_admin))
        names = [row[2] for row in rows[1:]]
        self.assertNotIn("=SUM(1+1)", names)
        self.assertIn("'=SUM(1+1)", names)

    def test_commas_quotes_and_newlines_in_detail_stay_in_one_cell(self):
        record_event(self.admin_a, "user.name_changed", organization=self.org_a, detail='a,"b"\nline2')
        rows = read_csv(self.get(self.admin_a))
        self.assertIn('a,"b"\nline2', [row[-1] for row in rows[1:]])
        self.assertTrue(all(len(row) == 5 for row in rows))

    def test_unicode_and_emoji_survive(self):
        record_event(self.admin_a, "user.name_changed", organization=self.org_a, detail="Zoë 名前 \U0001F600")
        rows = read_csv(self.get(self.admin_a))
        self.assertIn("Zoë 名前 \U0001F600", [row[-1] for row in rows[1:]])

    def test_every_row_has_as_many_cells_as_the_header(self):
        record_event(None, "system.job", organization=self.org_a)
        for user in (self.admin_a, self.super_admin):
            rows = read_csv(self.get(user))
            self.assertTrue(all(len(row) == len(rows[0]) for row in rows))

    def test_system_entry_without_actor_is_written_as_system(self):
        record_event(None, "system.job", organization=self.org_a)
        rows = read_csv(self.get(self.admin_a))
        self.assertIn("System", [row[1] for row in rows[1:]])

    def test_no_status_column_in_the_csv(self):
        for user in (self.admin_a, self.super_admin):
            self.assertNotIn("Status", read_csv(self.get(user))[0])

    # --- filters, dates, size ---
    def test_date_range_filters_the_export(self):
        self.assertEqual(len(read_csv(self.get(self.admin_a, {"from": "2999-01-01"}))), 1)
        self.assertEqual(len(read_csv(self.get(self.admin_a, {"to": "2000-01-01"}))), 1)

    def test_same_day_from_and_to_include_today(self):
        today = AuditLog.objects.filter(organization=self.org_a).first().created_at.astimezone().date()
        rows = read_csv(self.get(self.admin_a, {"from": today.isoformat(), "to": today.isoformat()}))
        self.assertGreaterEqual(len(rows), 2)

    def test_from_after_to_is_refused_and_not_audited(self):
        response = self.get(self.admin_a, {"from": "2026-12-05", "to": "2026-12-01"})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(AuditLog.objects.filter(action="audit_log.exported").exists())

    def test_action_filter_limits_rows(self):
        record_event(self.admin_a, "monitoring.started", organization=self.org_a)
        rows = read_csv(self.get(self.admin_a, {"action": "monitoring.started"}))
        self.assertEqual([row[2] for row in rows[1:]], ["Monitoring started"])

    def test_search_and_sort_params_together_do_not_break_the_export(self):
        rows = read_csv(self.get(self.admin_a, {"q": "a-secret", "sort": "nonsense", "dir": "sideways"}))
        self.assertEqual(len(rows), 2)

    def test_large_result_set_all_rows_exported(self):
        AuditLog.objects.bulk_create(
            [
                AuditLog(actor=self.admin_a, actor_email="admin@a.test", action="user.name_changed", organization=self.org_a, detail=f"bulk{i}")
                for i in range(1200)
            ]
        )
        rows = read_csv(self.get(self.admin_a))
        self.assertEqual(len(rows) - 1, 1201)
        entry = AuditLog.objects.get(action="audit_log.exported")
        self.assertEqual(entry.detail, "1201 entries")

    def test_page_param_does_not_limit_export(self):
        for i in range(30):
            record_event(self.admin_a, "user.name_changed", organization=self.org_a, detail=f"p{i}")
        rows = read_csv(self.get(self.admin_a, {"page": "2"}))
        self.assertEqual(len(rows) - 1, 31)

    # --- audit and headers ---
    def test_audit_entry_has_no_filter_text_or_personal_data(self):
        self.get(self.admin_a, {"q": "a-secret-note"})
        entry = AuditLog.objects.get(action="audit_log.exported")
        self.assertEqual(entry.detail, "1 entries")
        self.assertNotIn("secret", entry.detail)
        self.assertEqual(entry.target_id, "")

    def test_each_download_writes_one_entry(self):
        self.get(self.admin_a)
        self.get(self.admin_a)
        self.assertEqual(AuditLog.objects.filter(action="audit_log.exported").count(), 2)

    def test_refused_dates_and_denied_roles_leave_no_export_entry(self):
        manager = make_user("m@a.test", Role.MANAGER, self.org_a)
        self.get(manager)
        self.get(self.admin_a, {"from": "bad"})
        self.assertFalse(AuditLog.objects.filter(action="audit_log.exported").exists())

    def test_response_is_not_cached_and_is_an_attachment(self):
        response = self.get(self.admin_a)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertTrue(response["Content-Disposition"].startswith("attachment"))

    def test_admin_download_audit_entry_belongs_to_admin_org_and_is_invisible_to_other_org(self):
        self.get(self.admin_a)
        self.assertNotIn("audit_log.exported", self.get(self.admin_b).content.decode())
        self.assertIn("Audit log exported", self.get(self.admin_a).content.decode())


class AuditListStatusRemovedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.other = make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.super_admin = make_super_admin()
        record_event(cls.admin, "monitoring.started", organization=cls.org)
        record_event(cls.admin, "device.revoked", organization=cls.org)
        record_event(cls.admin, "user.name_changed", organization=cls.org, detail="x")
        cls.url = reverse("audit_log_list")

    def test_status_param_is_ignored_and_all_rows_still_show(self):
        self.client.force_login(self.admin)
        for value in ("Active", "Revoked", "Recorded", "<script>", ""):
            with self.subTest(value=value):
                response = self.client.get(self.url, {"status": value})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(response.context["listing"]["page"].object_list), 3)

    def test_status_param_does_not_filter_the_export(self):
        self.client.force_login(self.admin)
        rows = read_csv(self.client.get(reverse("audit_log_export"), {"status": "Active"}))
        self.assertEqual(len(rows) - 1, 3)

    def test_page_has_no_status_column_or_filter_for_both_roles(self):
        for user in (self.admin, self.super_admin):
            self.client.force_login(user)
            html = self.client.get(self.url).content.decode()
            self.assertNotIn(">Status<", html)
            self.assertNotIn('name="status"', html)
            self.assertNotIn("al-badge", html)

    def test_super_admin_organization_filter_still_works_after_filter_index_change(self):
        record_event(self.super_admin, "organization.created", organization=self.other)
        self.client.force_login(self.super_admin)
        response = self.client.get(self.url, {"organization": self.other.pk})
        self.assertEqual(len(response.context["listing"]["page"].object_list), 1)
        self.assertContains(response, f'<option value="{self.other.pk}" selected>')
        # Action filter dropdown is still the first filter.
        self.assertContains(response, 'name="action"')

    def test_export_link_carries_the_current_filters_and_dates(self):
        self.client.force_login(self.admin)
        html = self.client.get(self.url, {"q": "x", "from": "2026-01-01", "to": "2026-12-31"}).content.decode()
        link = html.split('href="' + reverse("audit_log_export"))[1].split('"')[0]
        self.assertIn("q=x", link)
        self.assertIn("from=2026-01-01", link)
        self.assertIn("to=2026-12-31", link)

    def test_export_link_hidden_when_dates_are_invalid(self):
        self.client.force_login(self.admin)
        html = self.client.get(self.url, {"from": "nope"}).content.decode()
        self.assertNotIn(reverse("audit_log_export"), html)

    def test_export_link_shown_to_admin_and_super_admin(self):
        for user in (self.admin, self.super_admin):
            self.client.force_login(user)
            self.assertContains(self.client.get(self.url), reverse("audit_log_export"))
