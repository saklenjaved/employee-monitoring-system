"""UI standard checks for the Super Admin pages: labelled tables, a skip link and an informative deactivate dialog."""
import re

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.factories import make_membership
from devices.models import Device
from organizations.models import Organization

PASSWORD = "a-long-test-password-1"


class SuperAdminUiStandardTests(TestCase):
    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.org = Organization.objects.create(name="Northwind Analytics")
        cls.other = Organization.objects.create(name="Other Co")
        cls.super_admin = User.objects.create_superuser(email="super@platform.test", password=PASSWORD, full_name="Super")
        for number in range(2):
            User.objects.create_user(
                email=f"emp{number}@n.test", password=PASSWORD, full_name=f"Emp {number}", role=Role.EMPLOYEE, organization=cls.org
            )
        # People of another organization must never change the numbers in this organization's dialog.
        User.objects.create_user(email="emp@o.test", password=PASSWORD, full_name="Emp O", role=Role.EMPLOYEE, organization=cls.other)

    def _dialog_text(self, html):
        match = re.search(r'data-confirm="(Deactivate[^"]*)"', html)
        self.assertIsNotNone(match, "no deactivate confirmation on the page")
        return match.group(1)

    def test_list_dialog_names_the_organization_and_its_own_counts(self):
        self.client.force_login(self.super_admin)
        html = self.client.get(reverse("organization_list")).content.decode()
        text = self._dialog_text(html)
        self.assertIn("Northwind Analytics", text)
        self.assertIn("2 employees", text)
        self.assertIn("0 devices", text)
        self.assertIn("reactivate", text)

    def test_detail_dialog_names_the_organization_and_counts_match(self):
        self.client.force_login(self.super_admin)
        html = self.client.get(reverse("organization_detail", args=[self.org.pk])).content.decode()
        text = self._dialog_text(html)
        self.assertIn("Northwind Analytics", text)
        self.assertIn("2 employees", text)

    def test_single_employee_is_not_pluralized(self):
        self.client.force_login(self.super_admin)
        html = self.client.get(reverse("organization_list")).content.decode()
        other_dialog = [m for m in re.findall(r'data-confirm="(Deactivate[^"]*)"', html) if "Other Co" in m][0]
        self.assertIn("1 employee.", other_dialog)

    def test_every_super_admin_table_header_has_a_scope(self):
        self.client.force_login(self.super_admin)
        for name in ("organization_list", "admin_list", "audit_log_list", "dashboard"):
            html = self.client.get(reverse(name), follow=True).content.decode()
            for header in re.findall(r"<th\b[^>]*>", html):
                self.assertIn('scope="col"', header, f"{name}: {header}")

    def test_skip_link_is_first_and_targets_the_main_area(self):
        self.client.force_login(self.super_admin)
        html = self.client.get(reverse("organization_list")).content.decode()
        self.assertLess(html.index('href="#main"'), html.index('class="sidebar"'))
        self.assertRegex(html, r'<main[^>]*id="main"')


class DeactivateDialogDeviceCountTests(TestCase):
    def test_only_active_devices_of_this_organization_are_counted(self):
        from analytics.tests.helpers import make_device

        org = Organization.objects.create(name="Counted Co")
        other = Organization.objects.create(name="Elsewhere Co")
        mine = User.objects.create_user(email="e@c.test", password=PASSWORD, full_name="E", role=Role.EMPLOYEE, organization=org)
        theirs = User.objects.create_user(email="e@x.test", password=PASSWORD, full_name="X", role=Role.EMPLOYEE, organization=other)
        make_device(mine, "one")
        make_device(mine, "two")
        revoked = make_device(mine, "revoked")
        Device.objects.filter(pk=revoked.pk).update(is_active=False)
        make_device(theirs, "foreign")
        sa = User.objects.create_superuser(email="s@p.test", password=PASSWORD, full_name="S")
        self.client.force_login(sa)
        html = self.client.get(reverse("organization_list")).content.decode()
        text = [m for m in re.findall(r'data-confirm="(Deactivate[^"]*)"', html) if "Counted Co" in m][0]
        self.assertIn("2 devices", text)
        detail = self.client.get(reverse("organization_detail", args=[org.pk])).content.decode()
        self.assertIn("2 devices", re.search(r'data-confirm="(Deactivate[^"]*)"', detail).group(1))


class SharedListHeadTests(TestCase):
    def test_admin_list_header_is_in_a_thead_and_every_header_has_a_name(self):
        sa = User.objects.create_superuser(email="s2@p.test", password=PASSWORD, full_name="S")
        User.objects.create_user(email="adm@n.test", password=PASSWORD, full_name="Adm", role=Role.ADMIN, organization=Organization.objects.create(name="Head Co"))
        self.client.force_login(sa)
        html = self.client.get(reverse("admin_list")).content.decode()
        head = re.search(r"<thead>(.*?)</thead>", html, re.S)
        self.assertIsNotNone(head, "the header row must be inside <thead> so it can be hidden on phones")
        for cell in re.findall(r"<th\b[^>]*>(.*?)</th>", head.group(1), re.S):
            self.assertTrue(re.sub(r"<[^>]+>", "", cell).strip(), "empty column header")


class EmptyListStateTests(TestCase):
    def setUp(self):
        cache.clear()
        self.sa = User.objects.create_superuser(email="s3@p.test", password=PASSWORD, full_name="S")

    def test_an_empty_admin_list_shows_the_empty_block_and_no_header_row(self):
        self.client.force_login(self.sa)
        html = self.client.get(reverse("admin_list")).content.decode()
        self.assertIn("No Admin accounts yet", html)
        self.assertNotIn("<thead>", html)

    def test_an_empty_audit_search_shows_reset_and_no_header_row(self):
        self.client.force_login(self.sa)
        html = self.client.get(reverse("audit_log_list"), {"q": "zzz-no-match"}).content.decode()
        self.assertIn("No entries match", html)
        self.assertNotIn("<thead>", html)

    def test_organization_figures_use_the_audit_date_format(self):
        org = Organization.objects.create(name="Fmt Co")
        self.client.force_login(self.sa)
        html = self.client.get(reverse("organization_detail", args=[org.pk])).content.decode()
        self.assertRegex(html, r"updated \d{1,2} [A-Z][a-z]{2} \d{4}, \d{2}:\d{2} [AP]M")


class OrganizationHealthLineTests(TestCase):
    def setUp(self):
        cache.clear()
        self.sa = User.objects.create_superuser(email="s4@p.test", password=PASSWORD, full_name="S")
        self.org = Organization.objects.create(name="Health Co")

    def _page(self):
        self.client.force_login(self.sa)
        return self.client.get(reverse("organization_detail", args=[self.org.pk])).content.decode()

    def test_an_organization_without_an_active_admin_says_so(self):
        html = self._page()
        self.assertIn("No active Admin", html)
        self.assertNotIn("All clear", html)

    def test_an_organization_with_an_active_admin_and_no_people_is_all_clear(self):
        User.objects.create_user(email="a@h.test", password=PASSWORD, full_name="A", role=Role.ADMIN, organization=self.org)
        html = self._page()
        self.assertIn("All clear", html)
        self.assertNotIn("No active Admin", html)

    def test_people_without_any_pc_are_flagged_and_other_organizations_do_not_leak_in(self):
        User.objects.create_user(email="a@h.test", password=PASSWORD, full_name="A", role=Role.ADMIN, organization=self.org)
        User.objects.create_user(email="e@h.test", password=PASSWORD, full_name="E", role=Role.EMPLOYEE, organization=self.org)
        other = Organization.objects.create(name="Other Health")
        User.objects.create_user(email="x@o.test", password=PASSWORD, full_name="X", role=Role.EMPLOYEE, organization=other)
        html = self._page()
        self.assertIn("No PC connected", html)
        self.assertIn("1 person", html)

    def test_a_deactivated_organization_shows_no_health_alarm(self):
        self.org.is_active = False
        self.org.save()
        html = self._page()
        self.assertIn("deactivated", html)
        self.assertNotIn("No active Admin", html)

    def test_the_old_figure_tiles_and_admin_tile_are_gone(self):
        html = self._page()
        self.assertNotIn("org-fig-value", html)
        self.assertNotIn("Total Admins", html)


class AdminActionRedirectTests(TestCase):
    def setUp(self):
        cache.clear()
        self.sa = User.objects.create_superuser(email="s5@p.test", password=PASSWORD, full_name="S")

    def test_the_database_refuses_an_admin_without_an_organization(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email="loose@x.test", password=PASSWORD, full_name="L", role=Role.ADMIN)

    def test_the_redirect_helper_falls_back_to_the_admins_list_without_an_organization(self):
        from organizations.views import _back_to_organization

        self.assertEqual(_back_to_organization(User(role=Role.ADMIN)).url, reverse("admin_list"))

    def test_only_the_super_admin_can_create_an_organization(self):
        org = Organization.objects.create(name="Some Co")
        admin = User.objects.create_user(email="a@s.test", password=PASSWORD, full_name="A", role=Role.ADMIN, organization=org)
        make_membership(admin)
        self.client.force_login(admin)
        response = self.client.post(reverse("organization_create"), {"name": "Sneaky Co"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Organization.objects.filter(name="Sneaky Co").exists())
