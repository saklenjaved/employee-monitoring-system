"""UX-102 attacks: the "n devices with status Connection failed" figure and the "Show PCs" list must be the same PCs.

Expected values are hand-worked from the ticket, ui-ux-standard 0.1 and 0.3, and the tenant and role rules.
"""
import re
import secrets
from datetime import timedelta

from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_super_admin, make_user
from accounts.transfers import start_transfer
from devices.models import Device, MonitoringStart, SetupWindow
from devices.services import record_heartbeat
from workforce.lifecycle import complete_transfer, remove_person
from workforce.services import set_person_active
from analytics.tests.helpers import with_fresh_totals


def pc(user, name, error="sync_failed", seen_ago=timedelta(0), active=True, organization=None):
    """One PC of `user`. `seen_ago=None` means the agent never checked in."""
    last_seen = None if seen_ago is None else timezone.now() - seen_ago
    return Device.objects.create(
        organization=organization or user.organization,
        user=user,
        name=name,
        os_version="Windows 11",
        agent_version="0.1.0",
        credential_hash=secrets.token_hex(32),
        credential_expires_at=timezone.now() + timedelta(days=30),
        last_seen_at=last_seen,
        last_error_code=error,
        is_active=active,
    )


def table_body(response):
    return response.content.decode().split("<tbody>", 1)[1].split("</tbody>", 1)[0]


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a, "Ada Admin")
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b, "Bob Admin")

    def person(self, name, role=Role.EMPLOYEE, organization=None):
        organization = organization or self.org_a
        slug = name.lower().replace(" ", ".")
        return make_user(f"{slug}@{organization.pk}.test", role, organization, name)

    def failed_list(self, user=None, **params):
        self.client.force_login(user or self.admin_a)
        return self.client.get(reverse("deployment"), {"connection": "failed", **params})

    def names(self, response):
        return sorted(row["device_name"] for row in response.context["rows"])

    def dashboard(self, user=None):
        self.client.force_login(user or self.admin_a)
        return self.client.get(reverse("dashboard_organization"))

    def counted(self, response):
        """The number the Admin reads in the Needs attention row, or 0 when there is no row."""
        found = re.search(r"(\d+) devices? with status Connection failed", response.content.decode())
        return int(found.group(1)) if found else 0


@with_fresh_totals
class CountAndListAgreeTests(Base):
    def test_every_kind_of_owner_is_counted_and_listed_once_per_broken_pc(self):
        many = self.person("Mona Many")
        pc(many, "MANY-1")
        pc(many, "MANY-2", seen_ago=timedelta(days=2))
        pc(many, "MANY-NEVER-SEEN", seen_ago=None)
        pc(many, "MANY-HEALTHY", error="")
        pc(self.person("Max Manager", Role.MANAGER), "MANAGER-PC")
        pc(self.admin_a, "ADMIN-OWN-PC")
        off = self.person("Olly Off")
        pc(off, "OFF-PC")
        User.objects.filter(pk=off.pk).update(is_active=False)

        listed = self.failed_list()
        self.assertEqual(
            self.names(listed),
            ["ADMIN-OWN-PC", "MANAGER-PC", "MANY-1", "MANY-2", "MANY-NEVER-SEEN", "OFF-PC"],
        )
        self.assertContains(listed, "6 shown")
        dashboard = self.dashboard()
        self.assertEqual(self.counted(dashboard), 6)
        self.assertEqual(dashboard.context["command"]["devices"]["with_errors"], 6)
        body = table_body(listed)
        self.assertNotIn("MANY-HEALTHY", body)
        self.assertEqual(body.count("Connection failed</span>"), 6)

    def test_three_error_pcs_are_one_needs_attention_row_and_three_listed_pcs(self):
        owner = self.person("Tess Two")
        pc(owner, "ONE")
        pc(owner, "TWO")
        pc(self.admin_a, "THREE")
        User.objects.filter(organization=self.org_a).update(last_login=timezone.now())
        dashboard = self.dashboard()
        self.assertEqual(dashboard.context["live"]["attention_count"], 1)
        self.assertEqual(len(self.failed_list().context["rows"]), 3)

    def test_a_revoked_pc_is_neither_counted_nor_listed_and_does_not_block_all_clear(self):
        owner = self.person("Rex Revoked")
        pc(owner, "DEAD-PC", active=False)
        User.objects.filter(organization=self.org_a).update(last_login=timezone.now())
        working = pc(owner, "WORKING-PC", error="")
        # Monitored, so the PC is not waiting for a start (UX-140).
        now = timezone.now()
        Device.objects.filter(pk=working.pk).update(monitoring_state="active")
        MonitoringStart.objects.create(
            organization=self.org_a, user=owner, device=working, status=MonitoringStart.Status.CONFIRMED,
            expires_at=now, confirmed_at=now, authorized_until=now + timedelta(hours=8),
        )
        dashboard = self.dashboard()
        self.assertEqual(self.counted(dashboard), 0)
        self.assertEqual(dashboard.context["live"]["attention_count"], 0)
        listed = self.failed_list()
        self.assertEqual(self.names(listed), [])
        self.assertNotContains(listed, "DEAD-PC")

    def test_a_heartbeat_without_an_error_takes_the_pc_off_both(self):
        owner = self.person("Hana Healed")
        healed = pc(owner, "HEALED")
        pc(owner, "STILL-BROKEN")
        record_heartbeat(healed, {"agent_version": "0.1.0", "session_type": "console", "queue_depth": 0})
        self.assertEqual(self.names(self.failed_list()), ["STILL-BROKEN"])
        self.assertEqual(self.counted(self.dashboard()), 1)

    def test_a_person_removed_through_the_product_leaves_no_ghost_row(self):
        gone = self.person("Remy Removed")
        pc(gone, "REMOVED-PC")
        remove_person(self.admin_a, gone)
        self.assertEqual(self.counted(self.dashboard()), 0)
        listed = self.failed_list()
        self.assertEqual(self.names(listed), [])
        self.assertNotContains(listed, "Remy Removed")

    def test_a_person_deactivated_and_reactivated_leaves_no_ghost_row(self):
        person = self.person("Dana Deactivated", Role.MANAGER)
        pc(person, "DEACTIVATED-PC")
        set_person_active(self.admin_a, person, False)
        self.assertEqual(self.counted(self.dashboard()), 0)
        self.assertEqual(self.names(self.failed_list()), [])
        set_person_active(self.admin_a, person, True)
        self.assertEqual(self.names(self.failed_list()), [])

    def test_a_transferred_person_is_gone_from_the_old_organization_and_not_shown_in_the_new_one(self):
        mover = self.person("Tina Transfer")
        pc(mover, "TRANSFER-PC")
        _, code = start_transfer(make_super_admin(), mover.email, self.org_b)
        _, error = complete_transfer(RequestFactory().post("/"), mover.email, code)
        self.assertEqual(error, "")
        for admin in (self.admin_a, self.admin_b):
            listed = self.failed_list(admin)
            self.assertEqual(self.names(listed), [])
            self.assertNotContains(listed, "TRANSFER-PC")
            self.assertEqual(self.counted(self.dashboard(admin)), 0)

    def test_a_long_list_is_not_cut_off(self):
        owner = self.person("Lou Long")
        for number in range(60):
            pc(owner, f"LONG-{number:02d}")
        self.assertEqual(len(self.failed_list().context["rows"]), 60)
        self.assertEqual(self.counted(self.dashboard()), 60)


class TenantAndRoleTests(Base):
    def setUp(self):
        self.mine = self.person("Amy Mine")
        pc(self.mine, "A-PC")
        theirs = self.person("Zed Theirs", organization=self.org_b)
        self.theirs = theirs
        pc(theirs, "B-PC-1")
        pc(self.person("Zoe Theirs", Role.MANAGER, self.org_b), "B-PC-2")

    def test_each_admin_sees_and_counts_only_their_own_organization(self):
        for admin, expected in ((self.admin_a, ["A-PC"]), (self.admin_b, ["B-PC-1", "B-PC-2"])):
            self.assertEqual(self.names(self.failed_list(admin)), expected)
            self.assertEqual(self.counted(self.dashboard(admin)), len(expected))

    def test_spoofed_organization_and_person_parameters_are_ignored(self):
        response = self.failed_list(
            organization_id=self.org_b.pk,
            organization=self.org_b.pk,
            org=self.org_b.pk,
            user_id=self.theirs.pk,
            employee_id=self.theirs.pk,
        )
        self.assertEqual(self.names(response), ["A-PC"])
        for secret in ("B-PC-1", "B-PC-2", "Zed Theirs", "Zoe Theirs", self.theirs.email):
            self.assertNotContains(response, secret)

    def test_searching_for_another_organizations_person_finds_nothing(self):
        response = self.failed_list(q="theirs")
        self.assertEqual(self.names(response), [])
        self.assertNotContains(response, self.theirs.email)
        self.assertNotContains(response, "B-PC-1")

    def test_manager_employee_and_super_admin_are_refused_and_get_no_pc(self):
        manager = self.person("Mel Manager", Role.MANAGER)
        for user in (manager, self.mine, make_super_admin()):
            response = self.failed_list(user)
            self.assertEqual(response.status_code, 403, user.role)
            self.assertNotIn("A-PC", response.content.decode())
            self.assertNotIn("B-PC-1", response.content.decode())

    def test_anonymous_and_deactivated_admin_are_sent_to_sign_in(self):
        response = self.client.get(reverse("deployment"), {"connection": "failed"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

        self.client.force_login(self.admin_a)
        User.objects.filter(pk=self.admin_a.pk).update(is_active=False)
        response = self.client.get(reverse("deployment"), {"connection": "failed"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_admin_of_a_deactivated_organization_gets_no_list(self):
        self.client.force_login(self.admin_a)
        type(self.org_a).objects.filter(pk=self.org_a.pk).update(is_active=False)
        response = self.client.get(reverse("deployment"), {"connection": "failed"})
        self.assertEqual(response.status_code, 302)


class LinksAndActionsTests(Base):
    def test_every_link_in_the_table_opens_for_the_admin(self):
        pc(self.person("Eve Employee"), "E-PC")
        manager = self.person("Moe Manager", Role.MANAGER)
        pc(manager, "M-PC")
        pc(self.admin_a, "AD-PC")
        off = self.person("Ian Inactive")
        pc(off, "I-PC")
        User.objects.filter(pk=off.pk).update(is_active=False)

        listed = self.failed_list()
        all_links = re.findall(r'<a href="([^"]+)"', table_body(listed))
        # Each failed row links to the installer (UX-143). Apart from that, Eve (monitoring page) and Moe and Ian
        # (People page) are the only links. The Admin has neither page, so no link.
        installer = reverse("deployment_installer")
        self.assertEqual(all_links.count(installer), 4)
        links = [link for link in all_links if link != installer]
        self.assertEqual(len(links), 3)
        for link in links:
            self.assertEqual(self.client.get(link).status_code, 200, link)
        self.assertNotIn(reverse("person_detail", args=[self.admin_a.pk]), links)
        self.assertNotIn(reverse("dashboard_employee", args=[manager.pk]), links)
        self.assertIn("Ada Admin", table_body(listed))

    def test_a_super_admin_owned_pc_in_the_organization_is_listed_without_a_link(self):
        root = make_super_admin()
        pc(root, "ROOT-PC", organization=self.org_a)
        listed = self.failed_list()
        self.assertEqual(self.names(listed), ["ROOT-PC"])
        self.assertEqual(self.counted(self.dashboard()), 1)
        # The only link a row may have is the installer link (UX-143). Nothing that opens a person's page.
        links = re.findall(r'<a href="([^"]+)"', table_body(self.failed_list()))
        self.assertEqual(links, [reverse("deployment_installer")])

    def test_no_row_offers_a_setup_link_or_start_button_even_when_the_records_would_invite_one(self):
        waiting = self.person("Will Window")
        pc(waiting, "WINDOW-PC")
        SetupWindow.objects.create(organization=self.org_a, user=waiting, expires_at=timezone.now() + timedelta(hours=1))
        running = self.person("Rita Running")
        device = pc(running, "RUNNING-PC")
        Device.objects.filter(pk=device.pk).update(monitoring_state="active")
        MonitoringStart.objects.create(
            organization=self.org_a,
            user=running,
            device=device,
            status=MonitoringStart.Status.CONFIRMED,
            expires_at=timezone.now(),
            authorized_until=timezone.now() + timedelta(hours=1),
        )
        pc(self.person("Max Manager", Role.MANAGER), "M-PC")
        body = table_body(self.failed_list())
        self.assertNotIn("<form", body)
        self.assertNotIn("<button", body)

    def test_a_pc_name_from_the_agent_is_shown_as_text_not_markup(self):
        pc(self.person("Hal Html"), '<script>x("é")</script>')
        listed = self.failed_list()
        self.assertNotContains(listed, "<script>x(")
        self.assertContains(listed, escape('<script>x("é")</script>'))


class FiltersCardsAndEmptyStateTests(Base):
    def setUp(self):
        owner = self.person("Kim Keeper")
        pc(owner, "OLD-BROKEN", seen_ago=timedelta(days=3))
        pc(owner, "NEW-GOOD", error="")
        pc(self.person("Mia Manager", Role.MANAGER), "MGR-BROKEN")
        self.person("Nan Nopc")

    def test_cards_and_setup_steps_do_not_change_when_the_error_filter_is_on(self):
        self.client.force_login(self.admin_a)
        plain = self.client.get(reverse("deployment"))
        filtered = self.failed_list()
        self.assertEqual(filtered.context["summary"], plain.context["summary"])
        self.assertEqual(filtered.context["setup_steps"], plain.context["setup_steps"])
        # Kim and Nan are the two active Employees; only Kim has installed.
        self.assertEqual(filtered.context["summary"]["employees"], 2)
        self.assertEqual(filtered.context["summary"]["installed"], 1)

    def test_the_removed_install_filter_never_hides_a_broken_pc(self):
        # UX-60 removed the Installation filter. An old bookmark with it must still list every broken PC.
        self.assertEqual(self.names(self.failed_list(install="waiting")), ["MGR-BROKEN", "OLD-BROKEN"])

    def test_search_matches_email_and_trims_spaces_and_case(self):
        self.assertEqual(self.names(self.failed_list(q="  KIM.KEEPER@  ")), ["OLD-BROKEN"])
        self.assertEqual(self.names(self.failed_list(q="mia")), ["MGR-BROKEN"])

    def test_no_errors_gives_an_empty_state_with_a_way_back_and_no_dashboard_row(self):
        Device.objects.update(last_error_code="")
        listed = self.failed_list()
        self.assertEqual(listed.status_code, 200)
        self.assertContains(listed, "0 shown")
        self.assertContains(listed, "Clear search and filters")
        self.assertNotIn("Kim Keeper", table_body(listed))
        self.assertNotContains(self.dashboard(), "?connection=failed")

    def test_a_broken_manager_pc_is_listed_when_there_are_no_employees_at_all(self):
        manager = self.person("Sol Solo", Role.MANAGER, self.org_b)
        pc(manager, "SOLO-PC")
        listed = self.failed_list(self.admin_b)
        self.assertEqual(self.names(listed), ["SOLO-PC"])
        self.assertNotContains(listed, "No active employees yet")

    def test_an_unknown_connection_value_does_not_show_the_error_rows(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("deployment"), {"connection": "FAILED"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["rows"]), [])


class QueryGrowthTests(Base):
    def queries_for_the_list(self):
        self.client.force_login(self.admin_a)
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(reverse("deployment"), {"connection": "failed"})
        self.assertEqual(response.status_code, 200)
        return len(captured)

    def test_more_broken_employee_pcs_do_not_add_queries(self):
        pc(self.person("Emp 0"), "PC-0")
        one = self.queries_for_the_list()
        for number in range(1, 15):
            pc(self.person(f"Emp {number}"), f"PC-{number}")
        self.assertEqual(self.queries_for_the_list(), one)

    def test_more_broken_manager_pcs_do_not_add_queries(self):
        # Non-Employee owners used to cost one extra query per PC (a lookup for each row).
        pc(self.person("Mgr 0", role=Role.MANAGER), "MPC-0")
        one = self.queries_for_the_list()
        for number in range(1, 15):
            pc(self.person(f"Mgr {number}", role=Role.MANAGER), f"MPC-{number}")
        self.assertEqual(self.queries_for_the_list(), one)
