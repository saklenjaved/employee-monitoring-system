"""UX-70 attacks: an Admin must never learn a Super Admin's email from the audit log, by any route."""
import csv
import io

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog
from audit.services import record_event

SECRET_1 = "aaa-first@platform.test"
SECRET_2 = "zzz-last@platform.test"


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a = make_org("Org A")
        cls.org_b = make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a, "Alice Admin")
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b, "Bob Admin")
        cls.manager = make_user("mgr@a.test", Role.MANAGER, cls.org_a)
        cls.employee = make_user("emp@a.test", Role.EMPLOYEE, cls.org_a)
        cls.sa1 = make_super_admin(SECRET_1)
        cls.sa1.full_name = "Zoe Zeta"  # name order is the opposite of email order
        cls.sa1.save()
        cls.sa2 = make_super_admin(SECRET_2)
        cls.sa2.full_name = "Adam Alpha"
        cls.sa2.save()
        record_event(cls.sa1, "organization.updated", organization=cls.org_a, target=cls.org_a)
        record_event(cls.sa2, "monitoring_policy.updated", organization=cls.org_a, target=cls.org_a)
        record_event(cls.sa1, "organization.updated", organization=cls.org_b, target=cls.org_b)
        record_event(cls.admin_a, "user.name_changed", organization=cls.org_a, detail="x")

    def page(self, user, **params):
        self.client.force_login(user)
        return self.client.get(reverse("audit_log_list"), params)

    def export(self, user, **params):
        self.client.force_login(user)
        return self.client.get(reverse("audit_log_export"), params)

    def who_order(self, response):
        return [row.who for row in response.context["listing"]["page"]]


class SortingTests(Base):
    def test_sorting_by_user_does_not_order_by_the_hidden_email(self):
        # Emails sort aaa < zzz, names sort Adam < Zoe. Ascending by User must follow what the Admin sees.
        response = self.page(self.admin_a, sort="who", dir="asc", q="")
        names = [w for w in self.who_order(response) if w in ("Zoe Zeta", "Adam Alpha")]
        self.assertEqual(names, sorted(names), "sort order leaks the email order of Super Admins")

    def test_descending_sort_does_not_follow_the_hidden_email(self):
        response = self.page(self.admin_a, sort="who", dir="desc")
        names = [w for w in self.who_order(response) if w in ("Zoe Zeta", "Adam Alpha")]
        self.assertEqual(names, sorted(names, reverse=True))

    def test_sorted_page_html_has_no_email(self):
        for direction in ("asc", "desc"):
            response = self.page(self.admin_a, sort="who", dir=direction)
            self.assertNotContains(response, SECRET_1)
            self.assertNotContains(response, SECRET_2)


class SearchTests(Base):
    def test_partial_and_case_variants_of_the_email_find_nothing(self):
        for q in ("AAA-FIRST", "aaa-first@", "@platform.test", "platform.test", "zzz-last", "ZZZ"):
            response = self.page(self.admin_a, q=q)
            self.assertEqual(list(response.context["listing"]["page"]), [], q)

    def test_email_search_combined_with_filters_and_dates_finds_nothing(self):
        response = self.page(
            self.admin_a, q="aaa-first", action="organization.updated", **{"from": "2020-01-01", "to": "2099-01-01"}
        )
        self.assertEqual(list(response.context["listing"]["page"]), [])

    def test_email_search_in_csv_export_finds_nothing(self):
        rows = list(csv.reader(io.StringIO(self.export(self.admin_a, q="aaa-first").content.decode())))
        self.assertEqual(len(rows), 1)  # header only

    def test_name_search_still_works_in_csv_and_is_case_insensitive(self):
        rows = list(csv.reader(io.StringIO(self.export(self.admin_a, q="zoe zeta").content.decode())))
        self.assertEqual([r[1] for r in rows[1:]], ["Zoe Zeta"])

    def test_admin_name_search_matches_by_full_name_inside_own_org(self):
        response = self.page(self.admin_a, q="Alice Admin")
        self.assertEqual([e.action for e in response.context["listing"]["page"]], ["user.name_changed"])

    def test_the_search_term_does_not_match_a_super_admin_of_another_org_entry(self):
        # Entry on Org B by Zoe is invisible to Admin A even when searched by her name.
        response = self.page(self.admin_a, q="Zoe")
        organizations = {e.organization_id for e in response.context["listing"]["page"]}
        self.assertEqual(organizations, {self.org_a.pk})


class RenderingTests(Base):
    def test_every_entry_by_a_super_admin_shows_name_in_cell_and_tooltip_only(self):
        response = self.page(self.admin_a)
        html = response.content.decode()
        self.assertIn('title="Zoe Zeta"', html)
        self.assertIn('title="Adam Alpha"', html)
        for secret in (SECRET_1, SECRET_2):
            self.assertNotIn(secret, html)

    def test_name_with_markup_is_escaped(self):
        self.sa1.full_name = '<script>alert(1)</script>"x'
        self.sa1.save()
        html = self.page(self.admin_a).content.decode()
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertNotIn(SECRET_1, html)

    def test_nameless_super_admin_in_csv_is_generic(self):
        self.sa2.full_name = ""
        self.sa2.save()
        body = self.export(self.admin_a).content.decode()
        self.assertIn("Platform administrator", body)
        self.assertNotIn(SECRET_2, body)

    def test_whitespace_only_name_does_not_show_a_blank_cell_or_email(self):
        self.sa2.full_name = "   "
        self.sa2.save()
        html = self.page(self.admin_a).content.decode()
        self.assertNotIn(SECRET_2, html)

    def test_super_admin_name_starting_with_a_formula_is_neutralised_in_csv(self):
        self.sa1.full_name = "=HYPERLINK(1)"
        self.sa1.save()
        body = self.export(self.admin_a).content.decode()
        self.assertIn("'=HYPERLINK(1)", body)

    def test_csv_hides_email_on_every_row_and_in_every_column(self):
        body = self.export(self.admin_a).content.decode()
        self.assertNotIn("platform.test", body)

    def test_the_export_audit_entry_never_holds_an_email(self):
        self.export(self.admin_a)
        entry = AuditLog.objects.get(action="audit_log.exported")
        self.assertNotIn("@", entry.detail)
        self.assertEqual(entry.organization_id, self.org_a.pk)

    def test_other_actions_by_a_super_admin_do_not_leak_in_detail_or_record(self):
        # The page must not print the email from any field of a super admin entry.
        record_event(self.sa1, "organization.updated", organization=self.org_a, target=self.org_a, detail="edited")
        html = self.page(self.admin_a).content.decode()
        self.assertNotIn("platform.test", html)


class ScopeTests(Base):
    def test_admin_sees_only_own_organization_even_for_super_admin_entries(self):
        response = self.page(self.admin_b)
        orgs = {e.organization_id for e in response.context["listing"]["page"]}
        self.assertEqual(orgs, {self.org_b.pk})
        self.assertNotContains(response, "Adam Alpha")  # Adam never acted in Org B

    def test_admin_b_csv_has_no_org_a_rows(self):
        body = self.export(self.admin_b).content.decode()
        self.assertNotIn("Adam Alpha", body)
        self.assertNotIn(SECRET_2, body)

    def test_platform_level_entries_are_not_shown_to_an_admin(self):
        record_event(self.sa1, "organization.created")  # no organization
        response = self.page(self.admin_a)
        self.assertTrue(all(e.organization_id == self.org_a.pk for e in response.context["listing"]["page"]))

    def test_manager_and_employee_get_no_page_and_no_csv(self):
        for user in (self.manager, self.employee):
            for name in ("audit_log_list", "audit_log_export"):
                self.client.force_login(user)
                response = self.client.get(reverse(name))
                self.assertIn(response.status_code, (403, 404), (user.role, name))
                self.assertNotIn(b"Zoe Zeta", response.content)
                self.assertNotIn(SECRET_1.encode(), response.content)

    def test_anonymous_gets_no_data(self):
        for name in ("audit_log_list", "audit_log_export"):
            response = self.client.get(reverse(name))
            self.assertNotEqual(response.status_code, 200)

    def test_super_admin_sees_every_email_everywhere(self):
        response = self.page(self.sa1)
        self.assertContains(response, SECRET_1)
        self.assertContains(response, SECRET_2)
        body = self.export(self.sa1).content.decode()
        self.assertIn(SECRET_1, body)
        self.assertIn(SECRET_2, body)

    def test_an_admin_who_is_not_a_super_admin_still_shows_email_for_admin_actors(self):
        # Hiding applies to the Super Admin role only, not to every actor.
        response = self.page(self.admin_a)
        self.assertContains(response, "admin@a.test")

    def test_entry_still_stores_the_user_id_and_email(self):
        entry = AuditLog.objects.filter(actor=self.sa2).first()
        self.assertEqual(entry.actor_id, self.sa2.pk)
        self.assertEqual(entry.actor_email, SECRET_2)
