"""Audit entries are immutable from every screen. Only `delete_entries` (for the future purge job) can remove them, and it always leaves a permanent record."""
from unittest import mock

from django.contrib.admin.sites import site as admin_site
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit import services
from audit.admin import AuditLogAdmin
from audit.models import AppendOnlyError, AuditDeletion, AuditLog
from audit.services import delete_entries, record_event
from organizations.models import Organization


class AuditDeleteBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.employee_a = make_user("e@a.test", Role.EMPLOYEE, cls.org_a)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b)
        cls.super_admin = make_super_admin()
        cls.list_url = reverse("audit_log_list")

    def make_entries(self, count, organization, action="department.created"):
        return [record_event(self.admin_a, action, organization=organization) for _ in range(count)]


class DeleteServiceTests(AuditDeleteBase):
    def test_super_admin_deletes_chosen_entries_and_the_deletion_is_recorded(self):
        keep, drop1, drop2 = self.make_entries(3, self.org_a)
        deleted = delete_entries(self.super_admin, AuditLog.objects.filter(pk__in=[drop1.pk, drop2.pk]), "selected")
        self.assertEqual(deleted, 2)
        self.assertEqual(list(AuditLog.objects.values_list("pk", flat=True)), [keep.pk])
        record = AuditDeletion.objects.get()
        self.assertEqual(
            (record.actor, record.actor_email, record.entry_count, record.method),
            (self.super_admin, "super@platform.test", 2, "selected"),
        )
        self.assertIsNotNone(record.created_at)

    def test_only_the_super_admin_may_delete(self):
        entries = self.make_entries(2, self.org_a)
        for actor in (self.admin_a, self.employee_a, self.admin_b, None):
            with self.assertRaises(PermissionDenied):
                delete_entries(actor, AuditLog.objects.all(), "selected")
        self.assertEqual(AuditLog.objects.count(), 2)
        self.assertFalse(AuditDeletion.objects.exists())
        self.assertEqual(len(entries), 2)

    def test_deleting_audit_entries_never_touches_accounts_or_organizations(self):
        self.make_entries(3, self.org_a)
        users, organizations = User.objects.count(), Organization.objects.count()
        delete_entries(self.super_admin, AuditLog.objects.all(), "matching")
        self.assertEqual((User.objects.count(), Organization.objects.count()), (users, organizations))
        self.assertEqual(AuditLog.objects.count(), 0)

    def test_a_large_deletion_runs_in_batches(self):
        self.make_entries(7, self.org_a)
        with mock.patch.object(services, "DELETE_BATCH_SIZE", 3):
            with self.assertNumQueries(1 + 3 + 1 + 2):  # read ids, 3 batch deletes, 1 savepoint pair, 1 record
                deleted = delete_entries(self.super_admin, AuditLog.objects.all(), "matching")
        self.assertEqual(deleted, 7)
        self.assertEqual(AuditDeletion.objects.get().entry_count, 7)

    def test_nothing_to_delete_leaves_no_record(self):
        self.assertEqual(delete_entries(self.super_admin, AuditLog.objects.none(), "selected"), 0)
        self.assertFalse(AuditDeletion.objects.exists())

    def test_the_deletion_record_survives_and_cannot_be_changed_or_deleted(self):
        self.make_entries(1, self.org_a)
        delete_entries(self.super_admin, AuditLog.objects.all(), "single")
        record = AuditDeletion.objects.get()
        record.entry_count = 99
        with self.assertRaises(AppendOnlyError):
            record.save()
        with self.assertRaises(AppendOnlyError):
            record.delete()
        with self.assertRaises(AppendOnlyError):
            AuditDeletion.objects.all().delete()
        with self.assertRaises(AppendOnlyError):
            AuditDeletion.objects.all().update(entry_count=1)

    def test_the_record_stays_readable_when_the_actor_account_is_removed(self):
        extra = User.objects.create_superuser(email="other-super@platform.test", password="a-long-test-password-1", full_name="Other")
        self.make_entries(1, self.org_a)
        delete_entries(extra, AuditLog.objects.all(), "single")
        extra.delete()
        record = AuditDeletion.objects.get()
        self.assertIsNone(record.actor)
        self.assertEqual(record.actor_email, "other-super@platform.test")

    def test_entries_still_cannot_be_deleted_any_other_way(self):
        entry = self.make_entries(1, self.org_a)[0]
        with self.assertRaises(AppendOnlyError):
            entry.delete()
        with self.assertRaises(AppendOnlyError):
            AuditLog.objects.all().delete()
        self.assertEqual(AuditLog.objects.count(), 1)


class NoDeleteRouteTests(AuditDeleteBase):
    """The Audit logs page has no way to delete entries, for any role (decision 2026-12-06, ticket UX-30)."""

    def test_there_is_no_delete_route_or_url_name(self):
        from django.urls import NoReverseMatch

        with self.assertRaises(NoReverseMatch):
            reverse("audit_log_delete")

    def test_posting_to_the_old_delete_address_deletes_nothing_for_any_role(self):
        self.make_entries(3, self.org_a)
        for user in (self.super_admin, self.admin_a, self.employee_a):
            self.client.force_login(user)
            for payload in ({"single": "1"}, {"select_matching": "1"}, {"entry": ["1", "2"]}):
                response = self.client.post("/audit/delete/", payload)
                self.assertIn(response.status_code, (403, 404))
        self.assertEqual(AuditLog.objects.filter(action="department.created").count(), 3)

    def test_the_page_has_no_delete_controls_for_the_super_admin(self):
        self.make_entries(2, self.org_a)
        self.client.force_login(self.super_admin)
        html = self.client.get(self.list_url).content.decode()
        for text in ("al-select-all", 'name="entry"', "Delete selected", 'name="single"', "data-confirm", 'type="checkbox"'):
            self.assertNotIn(text, html)
        self.assertIn("cannot be edited or deleted", html)

    def test_the_page_has_no_delete_controls_for_an_admin(self):
        self.make_entries(2, self.org_a)
        self.client.force_login(self.admin_a)
        html = self.client.get(self.list_url).content.decode()
        for text in ("Delete", "name=\"single\"", "Removal history"):
            self.assertNotIn(text, html)

    def test_removal_history_is_read_only_and_only_for_the_super_admin(self):
        self.make_entries(2, self.org_a)
        delete_entries(self.super_admin, AuditLog.objects.filter(action="department.created"), "matching")
        self.client.force_login(self.super_admin)
        page = self.client.get(self.list_url).content.decode()
        self.assertIn("Removal history", page)
        self.assertIn("matching", page)
        self.client.force_login(self.admin_a)
        self.assertNotIn("Removal history", self.client.get(self.list_url).content.decode())

    def test_an_admin_still_sees_only_their_own_organization(self):
        mine = record_event(self.admin_a, "department.created", organization=self.org_a)
        record_event(self.admin_b, "team.created", organization=self.org_b)
        self.client.force_login(self.admin_a)
        response = self.client.get(self.list_url)
        self.assertEqual([row.pk for row in response.context["listing"]["page"]], [mine.pk])

    def test_employees_cannot_open_the_page(self):
        self.client.force_login(self.employee_a)
        self.assertEqual(self.client.get(self.list_url).status_code, 403)

    def test_the_super_admin_can_filter_by_organization_and_the_filter_is_shown(self):
        self.make_entries(1, self.org_a)
        record_event(self.admin_b, "team.created", organization=self.org_b)
        self.client.force_login(self.super_admin)
        response = self.client.get(self.list_url, {"organization": str(self.org_b.pk)})
        self.assertContains(response, 'name="organization"')
        self.assertEqual([row.organization_id for row in response.context["listing"]["page"]], [self.org_b.pk])

    def test_actions_are_shown_as_words_not_codes(self):
        record_event(self.admin_a, "membership.invited", organization=self.org_a)
        self.client.force_login(self.super_admin)
        html = self.client.get(self.list_url).content.decode()
        self.assertIn("Membership invited", html)
        self.assertNotIn(">membership.invited<", html)

    def test_there_are_no_summary_cards_and_no_ip_column(self):
        self.make_entries(1, self.org_a)
        self.client.force_login(self.super_admin)
        html = self.client.get(self.list_url).content.decode()
        for text in ("Total events", "Today's activities", "Security events", "IP address", "Not recorded"):
            self.assertNotIn(text, html)


class DjangoAdminTests(AuditDeleteBase):
    def setUp(self):
        self.model_admin = AuditLogAdmin(AuditLog, admin_site)

    def request_for(self, user):
        request = RequestFactory().post("/")
        request.user = user
        return request

    def test_nobody_can_add_change_or_delete_in_the_admin_site(self):
        for user in (self.super_admin, self.admin_a):
            request = self.request_for(user)
            self.assertFalse(self.model_admin.has_delete_permission(request))
            self.assertFalse(self.model_admin.has_add_permission(request))
            self.assertFalse(self.model_admin.has_change_permission(request))


class FilterScopeAndLabelTests(AuditDeleteBase):
    def test_an_admin_cannot_widen_the_scope_with_the_organization_filter(self):
        record_event(self.admin_a, "department.created", organization=self.org_a)
        theirs = record_event(self.admin_b, "team.created", organization=self.org_b)
        self.client.force_login(self.admin_a)
        response = self.client.get(self.list_url, {"organization": str(self.org_b.pk)})
        ids = [row.pk for row in response.context["listing"]["page"]]
        self.assertNotIn(theirs.pk, ids)

    def test_removal_history_uses_words_for_the_method(self):
        self.make_entries(1, self.org_a)
        delete_entries(self.super_admin, AuditLog.objects.filter(action="department.created"), "matching")
        self.client.force_login(self.super_admin)
        html = self.client.get(self.list_url).content.decode()
        self.assertIn("All matching a filter", html)
