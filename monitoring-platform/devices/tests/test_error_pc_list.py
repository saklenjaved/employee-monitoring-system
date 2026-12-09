"""UX-102: every PC the Admin dashboard counts as "with status Connection failed" is on the list its link opens."""
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from devices.models import Device
from devices.tests.test_not_connected_filter import make_device


def broken_pc(user, name, active=True, last_seen=None):
    device = make_device(user, last_seen=last_seen or timezone.now(), active=active)
    Device.objects.filter(pk=device.pk).update(name=name, last_error_code="sync_failed")
    return device


class ErrorPcListTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.manager_a = make_user("m@a.test", Role.MANAGER, cls.org_a, "Mia Manager")
        cls.two_pcs = make_user("two@a.test", Role.EMPLOYEE, cls.org_a, "Tia Twopcs")
        cls.gone = make_user("gone@a.test", Role.EMPLOYEE, cls.org_a, "Gil Gone")
        cls.healthy = make_user("ok@a.test", Role.EMPLOYEE, cls.org_a, "Hal Healthy")
        cls.other = make_user("e@b.test", Role.EMPLOYEE, cls.org_b, "Bea Secret")
        broken_pc(cls.two_pcs, "OLD-LAPTOP", last_seen=timezone.now() - timezone.timedelta(days=3))
        make_device(cls.two_pcs, last_seen=timezone.now())
        broken_pc(cls.manager_a, "MANAGER-PC")
        broken_pc(cls.gone, "GONE-PC")
        broken_pc(cls.healthy, "REVOKED-PC", active=False)
        broken_pc(cls.other, "OTHER-ORG-PC")
        User.objects.filter(pk=cls.gone.pk).update(is_active=False)

    def deployment(self, user=None, **params):
        self.client.force_login(user or self.admin_a)
        return self.client.get(reverse("deployment"), {"connection": "failed", **params})

    def listed(self, response):
        return sorted(row["device_name"] for row in response.context["rows"])

    def test_the_list_holds_exactly_the_pcs_the_dashboard_counts(self):
        response = self.deployment()
        self.assertEqual(self.listed(response), ["GONE-PC", "MANAGER-PC", "OLD-LAPTOP"])
        dashboard = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(dashboard.context["command"]["devices"]["with_errors"], 3)
        self.assertContains(dashboard, "3 devices with status Connection failed")
        self.assertNotContains(response, "OTHER-ORG-PC")
        self.assertNotContains(response, "Bea Secret")

    def test_only_an_employee_name_links_to_a_monitoring_page_and_no_link_is_dead(self):
        rows = {row["device_name"]: row for row in self.deployment().context["rows"]}
        self.assertEqual(rows["OLD-LAPTOP"]["url"], reverse("dashboard_employee", args=[self.two_pcs.pk]))
        for row in rows.values():
            self.assertFalse(row["can_start"])
            if row["url"]:
                self.assertEqual(self.client.get(row["url"]).status_code, 200, row["url"])

    def test_search_still_narrows_the_error_list(self):
        self.assertEqual(self.listed(self.deployment(q="mia")), ["MANAGER-PC"])
        self.assertEqual(self.listed(self.deployment(q="hal")), [])

    def test_the_pc_table_shows_each_person_who_has_a_pc(self):
        self.client.force_login(self.admin_a)
        rows = self.client.get(reverse("deployment")).context["rows"]
        # Hal has no PC, so he is on the People list only. Tia's PC is the one row.
        self.assertEqual(sorted({row["name"] for row in rows}), ["Tia Twopcs"])

    def test_a_broken_pc_never_says_no_action_needed_or_calls_its_owner_an_employee(self):
        response = self.deployment(q="mia")
        self.assertNotContains(response, "Fix on the PC")
        self.assertContains(response, "on this PC, or check the PC with IT.")
        self.assertContains(response, '<th scope="col">Person</th>', html=True)
        self.assertNotContains(response, "No action needed")
        self.assertNotContains(response, "Ask the employee to reinstall")

    def test_an_empty_error_list_talks_about_pcs(self):
        response = self.deployment(q="nobody-like-this")
        self.assertContains(response, "No PCs with an error match.")
        self.assertNotContains(response, "No employees match")

    def test_a_manager_cannot_open_the_error_list(self):
        self.assertEqual(self.deployment(user=self.manager_a).status_code, 403)
