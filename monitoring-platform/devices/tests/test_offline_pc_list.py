"""UX-59: the "n devices with status Device offline" figure and the "Show PCs" list must be the same PCs.

Expected values are hand-worked from ui-ux-standard 0.1 and 0.3 and the tenant and role rules.
"""
import re
from datetime import timedelta

from django.conf import settings
from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.factories import make_super_admin
from devices.tests.test_error_pc_list_attacks import Base, pc, table_body

HOUR = timedelta(hours=1)


class OfflineBase(Base):
    def offline_list(self, user=None, **params):
        self.client.force_login(user or self.admin_a)
        return self.client.get(reverse("deployment"), {"connection": "offline", **params})

    def off(self, user, name, **fields):
        fields.setdefault("seen_ago", HOUR)
        fields.setdefault("error", "")
        return pc(user, name, **fields)

    def disconnected(self, response):
        found = re.search(r"(\d+) devices? with status Device offline", response.content.decode())
        return int(found.group(1)) if found else 0


class CountAndListAgreeTests(OfflineBase):
    def test_every_kind_of_owner_and_stage_is_counted_and_listed(self):
        many = self.person("Mona Many")
        self.off(many, "MANY-1")
        self.off(many, "MANY-2", seen_ago=timedelta(days=2))
        self.off(many, "MANY-NEVER", seen_ago=None)
        self.off(many, "MANY-BROKEN", error="sync_failed")
        self.off(many, "MANY-ONLINE", seen_ago=timedelta(0))
        self.off(many, "MANY-REVOKED", active=False)
        self.off(self.person("Max Manager", Role.MANAGER), "MANAGER-PC")
        self.off(self.admin_a, "ADMIN-PC")
        gone = self.person("Gina Gone")
        self.off(gone, "GONE-PC")
        User.objects.filter(pk=gone.pk).update(is_active=False)

        listed = self.offline_list()
        self.assertEqual(
            self.names(listed),
            ["ADMIN-PC", "GONE-PC", "MANAGER-PC", "MANY-1", "MANY-2", "MANY-BROKEN", "MANY-NEVER"],
        )
        self.assertEqual(self.disconnected(self.dashboard()), 7)
        body = table_body(listed)
        for name in ("ADMIN-PC", "MANY-BROKEN", "MANY-NEVER"):
            self.assertIn(name, body)

    def test_the_online_window_edge_is_the_same_for_the_count_and_the_list(self):
        edge = timedelta(seconds=settings.DEVICE_ONLINE_SECONDS)
        person = self.person("Eve Edge")
        self.off(person, "JUST-INSIDE", seen_ago=edge - timedelta(seconds=30))
        self.off(person, "JUST-OUTSIDE", seen_ago=edge + timedelta(seconds=30))
        self.assertEqual(self.names(self.offline_list()), ["JUST-OUTSIDE"])
        self.assertEqual(self.disconnected(self.dashboard()), 1)

    def test_the_dashboard_link_opens_that_list_with_the_filter_selected(self):
        self.off(self.person("Lena Link"), "LINK-PC")
        page = self.dashboard().content.decode()
        row = re.search(r'1 device with status Device offline\.</span><a [^>]*class="go" href="([^"]+)">([^<]+)</a>', page)
        self.assertEqual(row.group(1), reverse("deployment") + "?connection=offline#employees")
        self.assertEqual(row.group(2), "Show Device offline")
        self.assertNotIn("Investigate", page)
        self.client.force_login(self.admin_a)
        target = self.client.get(row.group(1))
        self.assertContains(target, '<option value="offline" selected>Device offline</option>', html=True)
        self.assertContains(target, "LINK-PC")

    def test_search_narrows_the_offline_list(self):
        self.off(self.person("Sam Seek"), "SEEK-PC")
        self.off(self.person("Hana Hide"), "HIDE-PC")
        self.assertEqual(self.names(self.offline_list(q="seek")), ["SEEK-PC"])

    def test_no_offline_pc_means_no_row_and_an_empty_list(self):
        self.off(self.person("Olga On"), "ON-PC", seen_ago=timedelta(0))
        self.assertEqual(self.disconnected(self.dashboard()), 0)
        listed = self.offline_list()
        self.assertEqual(self.names(listed), [])
        self.assertContains(listed, "No PCs match your search or filters.")


class WhoMaySeeItTests(OfflineBase):
    def test_another_organizations_offline_pcs_are_never_counted_or_listed(self):
        self.off(self.person("Ben Other", organization=self.org_b), "B-SECRET-PC")
        self.off(self.admin_b, "B-ADMIN-PC")
        listed = self.offline_list(organization_id=self.org_b.pk)
        self.assertEqual(self.names(listed), [])
        self.assertNotContains(listed, "B-SECRET-PC")
        self.assertNotContains(listed, "Ben Other")
        self.assertEqual(self.disconnected(self.dashboard()), 0)

    def test_only_an_admin_opens_the_list(self):
        self.off(self.person("Vera Victim"), "VICTIM-PC")
        users = [self.person("Mick Mgr", Role.MANAGER), self.person("Emil Emp"), make_super_admin()]
        for user in users:
            with self.subTest(role=user.role):
                response = self.offline_list(user)
                self.assertEqual(response.status_code, 403)
                self.assertNotIn(b"VICTIM-PC", response.content)

    def test_a_manager_row_has_no_employee_monitoring_link(self):
        manager = self.person("Mira Mgr", Role.MANAGER)
        self.off(manager, "MGR-PC")
        body = table_body(self.offline_list())
        self.assertNotIn(reverse("dashboard_employee", args=[manager.pk]), body)
