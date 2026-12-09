"""UX-124 attacks: the Description column shows a person or organization name, never "User #26".

The reference (type and number) stays in the CSV export only. An Admin must never learn a name from outside
their own organization, and nobody but the Super Admin's own session may see a Super Admin email.
"""
import csv
import io

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog
from audit.services import record_event

SA_EMAIL = "hidden-boss@platform.test"


def rows_of(response):
    return list(response.context["listing"]["page"])


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a = make_org("Alpha Org")
        cls.org_b = make_org("Bravo Org")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a, "Alice Admin")
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b, "Bob Admin")
        cls.emp_a = make_user("emp@a.test", Role.EMPLOYEE, cls.org_a, "Erin Alpha")
        cls.emp_b = make_user("emp@b.test", Role.EMPLOYEE, cls.org_b, "Ben Bravo")
        cls.sa = make_super_admin(SA_EMAIL)
        cls.sa.full_name = "Sam Superior"
        cls.sa.save()

    def page(self, user, **params):
        self.client.force_login(user)
        return self.client.get(reverse("audit_log_list"), params)

    def export(self, user, **params):
        self.client.force_login(user)
        return self.client.get(reverse("audit_log_export"), params)

    def raw(self, org, target_type="", target_id="", detail="", actor=None):
        return AuditLog.objects.create(
            actor=actor,
            actor_email=actor.email if actor else "",
            action="user.updated",
            organization=org,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
        )


class NoRecordNumberTests(Base):
    def test_description_shows_name_and_no_type_or_number(self):
        record_event(self.admin_a, "user.updated", organization=self.org_a, target=self.emp_a)
        response = self.page(self.admin_a)
        self.assertContains(response, "Erin Alpha")
        self.assertNotContains(response, f"User #{self.emp_a.pk}")
        self.assertNotRegex(response.content.decode(), r"User\s*#\d+")

    def test_organization_target_shows_organization_name(self):
        record_event(self.admin_a, "organization.updated", organization=self.org_a, target=self.org_a)
        response = self.page(self.admin_a)
        self.assertEqual(rows_of(response)[0].target_name, "Alpha Org")
        self.assertNotRegex(response.content.decode(), r"Organization\s*#\d+")

    def test_entry_without_target_shows_nothing_extra(self):
        self.raw(self.org_a, detail="plain", actor=self.admin_a)
        response = self.page(self.admin_a)
        self.assertEqual(rows_of(response)[0].target_name, "")
        self.assertNotContains(response, 'class="al-target"')

    def test_unknown_target_type_shows_no_name_and_no_number(self):
        self.raw(self.org_a, "devices.Device", "77", actor=self.admin_a)
        response = self.page(self.admin_a)
        self.assertEqual(rows_of(response)[0].target_name, "")
        self.assertNotContains(response, "Device #77")
        self.assertNotRegex(response.content.decode(), r"#77")

    def test_super_admin_also_sees_no_record_number(self):
        record_event(self.sa, "user.updated", organization=self.org_a, target=self.emp_a)
        response = self.page(self.sa)
        self.assertContains(response, "Erin Alpha")
        self.assertNotRegex(response.content.decode(), r"User\s*#\d+")

    def test_super_admin_sees_other_org_names(self):
        record_event(self.sa, "organization.updated", organization=self.org_b, target=self.org_b)
        record_event(self.sa, "user.updated", organization=self.org_b, target=self.emp_b)
        response = self.page(self.sa)
        names = {r.target_name for r in rows_of(response)}
        self.assertEqual(names, {"Bravo Org", "Ben Bravo"})


class TenantIsolationTests(Base):
    def test_admin_gets_no_name_for_person_in_another_organization(self):
        # A stray entry in org A whose target is a person of org B.
        self.raw(self.org_a, "accounts.User", str(self.emp_b.pk), actor=self.admin_a)
        response = self.page(self.admin_a)
        self.assertEqual(rows_of(response)[0].target_name, "")
        self.assertNotContains(response, "Ben Bravo")
        self.assertNotRegex(response.content.decode(), r"User\s*#\d+")

    def test_admin_gets_no_name_for_another_organization_itself(self):
        self.raw(self.org_a, "organizations.Organization", str(self.org_b.pk), actor=self.admin_a)
        response = self.page(self.admin_a)
        self.assertEqual(rows_of(response)[0].target_name, "")
        self.assertNotContains(response, "Bravo Org")

    def test_person_who_moved_to_other_organization_loses_their_name(self):
        record_event(self.admin_a, "user.updated", organization=self.org_a, target=self.emp_a)
        self.emp_a.organization = self.org_b
        self.emp_a.save()
        response = self.page(self.admin_a)
        self.assertNotContains(response, "Erin Alpha")

    def test_admin_b_does_not_see_org_a_entries_or_names(self):
        record_event(self.admin_a, "user.updated", organization=self.org_a, target=self.emp_a)
        response = self.page(self.admin_b)
        self.assertEqual(rows_of(response), [])
        self.assertNotContains(response, "Erin Alpha")

    def test_super_admin_as_target_never_gives_admin_a_name_or_email(self):
        # A Super Admin has no organization, so an Admin gets no name for them.
        self.raw(self.org_a, "accounts.User", str(self.sa.pk), actor=self.admin_a)
        response = self.page(self.admin_a)
        self.assertEqual(rows_of(response)[0].target_name, "")
        self.assertNotContains(response, "Sam Superior")
        self.assertNotContains(response, SA_EMAIL)

    def test_org_name_is_not_resolved_for_a_user_type_with_same_number(self):
        # Type must matter: a User target whose number equals an organization's pk must not show the org name.
        self.raw(self.org_a, "accounts.User", str(self.org_a.pk), actor=self.admin_a)
        response = self.page(self.admin_a)
        name = rows_of(response)[0].target_name
        self.assertNotEqual(name, "Alpha Org")

    def test_admin_with_other_org_name_cannot_find_it_by_search_in_description(self):
        self.raw(self.org_a, "accounts.User", str(self.emp_b.pk), actor=self.admin_a)
        response = self.page(self.admin_a, q="Ben Bravo")
        self.assertEqual(rows_of(response), [])


class SuperAdminEmailTests(Base):
    def test_super_admin_email_never_appears_for_admin_with_names_shown(self):
        record_event(self.sa, "user.updated", organization=self.org_a, target=self.emp_a)
        record_event(self.sa, "organization.updated", organization=self.org_a, target=self.org_a)
        response = self.page(self.admin_a)
        self.assertNotContains(response, SA_EMAIL)
        self.assertContains(response, "Sam Superior")
        self.assertContains(response, "Erin Alpha")

    def test_csv_for_admin_hides_super_admin_email(self):
        record_event(self.sa, "user.updated", organization=self.org_a, target=self.emp_a)
        response = self.export(self.admin_a)
        self.assertNotIn(SA_EMAIL, response.content.decode())


class BadTargetTests(Base):
    def test_deleted_person_target_shows_nothing_without_error(self):
        ghost = make_user("ghost@a.test", Role.EMPLOYEE, self.org_a, "Gus Ghost")
        record_event(self.admin_a, "user.updated", organization=self.org_a, target=ghost)
        pk = ghost.pk
        ghost.memberships.all().delete()
        ghost.delete()
        response = self.page(self.admin_a)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rows_of(response)[0].target_name, "")
        self.assertNotRegex(response.content.decode(), r"User\s*#\d+")
        self.assertNotContains(response, "Gus Ghost")

    def test_deleted_organization_target_shows_nothing_for_super_admin(self):
        gone = make_org("Gone Org")
        record_event(self.sa, "organization.deleted", organization=None, target=gone)
        pk = gone.pk
        gone.delete()
        response = self.page(self.sa)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(rows_of(response)[0].target_name, "")
        self.assertNotRegex(response.content.decode(), r"Organization\s*#\d+")

    def test_non_numeric_target_id_does_not_crash(self):
        for bad in ("abc", "-5", "1.5", " 3", ""):
            self.raw(self.org_a, "accounts.User", bad, actor=self.admin_a)
            self.raw(self.org_a, "organizations.Organization", bad, actor=self.admin_a)
        response = self.page(self.admin_a)
        self.assertEqual(response.status_code, 200)
        self.assertEqual({r.target_name for r in rows_of(response)}, {""})

    def test_huge_numeric_target_id_does_not_crash(self):
        # A number larger than the database integer must not turn the page into a 500.
        self.raw(self.org_a, "accounts.User", "9" * 30, actor=self.admin_a)
        self.raw(self.org_a, "organizations.Organization", "9" * 30, actor=self.admin_a)
        response = self.page(self.admin_a)
        self.assertEqual(response.status_code, 200)

    def test_unicode_digit_target_id_does_not_crash(self):
        # str.isdigit() is True for superscripts, but int() rejects them.
        for bad in ("²", "٣", "¹²"):
            AuditLog.objects.filter(target_type="accounts.User").exists()
            self.raw(self.org_a, "accounts.User", bad, actor=self.admin_a)
            response = self.page(self.admin_a)
            self.assertEqual(response.status_code, 200, repr(bad))
            self.assertEqual({r.target_name for r in rows_of(response)}, {""}, repr(bad))

    def test_unicode_digit_target_id_does_not_crash_in_csv(self):
        self.raw(self.org_a, "accounts.User", "²", actor=self.admin_a)
        self.assertEqual(self.export(self.admin_a).status_code, 200)

    def test_person_with_blank_name_shows_nothing_not_none_or_empty_reference(self):
        blank = make_user("blank@a.test", Role.EMPLOYEE, self.org_a, "   ")
        record_event(self.admin_a, "user.updated", organization=self.org_a, target=blank)
        response = self.page(self.admin_a)
        self.assertEqual(rows_of(response)[0].target_name, "")
        self.assertNotContains(response, "None")
        self.assertNotContains(response, 'class="al-target"')
        self.assertNotRegex(response.content.decode(), r"User\s*#\d+")


class EscapingTests(Base):
    def test_html_in_person_name_is_escaped(self):
        evil = make_user("evil@a.test", Role.EMPLOYEE, self.org_a, "<script>alert(1)</script>")
        record_event(self.admin_a, "user.updated", organization=self.org_a, target=evil)
        response = self.page(self.admin_a)
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_html_in_organization_name_is_escaped_for_super_admin(self):
        evil = make_org('"><img src=x onerror=alert(1)>')
        record_event(self.sa, "organization.updated", organization=evil, target=evil)
        response = self.page(self.sa)
        self.assertNotContains(response, "<img src=x onerror=alert(1)>")


class QueryCountTests(Base):
    def _add(self, count):
        for i in range(count):
            person = make_user(f"p{i}-{count}@a.test", Role.EMPLOYEE, self.org_a, f"Person {i}")
            record_event(self.admin_a, "user.updated", organization=self.org_a, target=person)
            record_event(self.admin_a, "organization.updated", organization=self.org_a, target=self.org_a)

    def _queries(self, user):
        self.client.force_login(user)
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(reverse("audit_log_list"))
        self.assertEqual(response.status_code, 200)
        return len(ctx)

    def test_admin_query_count_does_not_grow_with_rows(self):
        self._add(2)
        small = self._queries(self.admin_a)
        self._add(15)
        large = self._queries(self.admin_a)
        self.assertEqual(small, large)

    def test_super_admin_query_count_does_not_grow_with_rows(self):
        self._add(2)
        small = self._queries(self.sa)
        self._add(15)
        large = self._queries(self.sa)
        self.assertEqual(small, large)


class CsvStillHasReferenceTests(Base):
    def test_csv_keeps_record_column_with_type_and_number(self):
        record_event(self.admin_a, "user.updated", organization=self.org_a, target=self.emp_a)
        response = self.export(self.admin_a)
        rows = list(csv.reader(io.StringIO(response.content.decode())))
        self.assertIn("Record", rows[0])
        col = rows[0].index("Record")
        self.assertEqual(rows[1][col], f"User #{self.emp_a.pk}")

    def test_csv_record_column_present_for_super_admin_and_org_target(self):
        record_event(self.sa, "organization.updated", organization=self.org_b, target=self.org_b)
        response = self.export(self.sa)
        rows = list(csv.reader(io.StringIO(response.content.decode())))
        col = rows[0].index("Record")
        self.assertEqual(rows[1][col], f"Organization #{self.org_b.pk}")

    def test_csv_record_for_deleted_target_still_has_reference(self):
        self.raw(self.org_a, "accounts.User", "424242", actor=self.admin_a)
        rows = list(csv.reader(io.StringIO(self.export(self.admin_a).content.decode())))
        col = rows[0].index("Record")
        self.assertEqual(rows[1][col], "User #424242")

    def test_page_header_row_still_labelled_for_description(self):
        record_event(self.admin_a, "user.updated", organization=self.org_a, target=self.emp_a)
        response = self.page(self.admin_a)
        self.assertNotRegex(response.content.decode(), r"\bUser #")
