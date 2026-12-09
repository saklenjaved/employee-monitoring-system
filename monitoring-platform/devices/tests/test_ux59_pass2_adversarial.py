"""UX-59 second adversarial pass: Needs attention links open the list they name.

Intent (docs/todo.md UX-59, ui-ux-standard 0.1, 0.2, 0.3 and 8, tenant-isolation and rbac rules):
each row links to the list it names, the link label matches that list, the list holds exactly what the row
counts, only the Admin's own organization is ever shown, and opening a list changes nothing.

Expected values are worked out by hand from that intent.
"""
import html
import re
import secrets
from datetime import timedelta
from unittest import mock
from urllib.parse import urldefrag

from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from accounts.models import Role, User
from accounts.tests.factories import make_super_admin, make_user
from accounts.transfers import start_transfer
from audit.models import AuditLog
from devices.models import Device, MonitoringStart, PairingRequest, SetupWindow
from devices.services import record_heartbeat, revoke_device
from devices.tests.test_error_pc_list_attacks import Base, pc, table_body
from monitoring.models import MonitoringPolicy
from workforce.lifecycle import complete_transfer, remove_person
from workforce.services import set_person_active

HOUR = timedelta(hours=1)
HEARTBEAT = {"agent_version": "0.1.0", "session_type": "console", "queue_depth": 0}


def off_pc(user, name, **fields):
    """A healthy PC last seen an hour ago, unless the test says otherwise."""
    fields.setdefault("error", "")
    fields.setdefault("seen_ago", HOUR)
    return pc(user, name, **fields)


def waiting_request(organization, name):
    return PairingRequest.objects.create(
        organization=organization,
        poll_token_hash=secrets.token_hex(32),
        device_name=name,
        os_version="Windows 11",
        agent_version="0.1.0",
        expires_at=timezone.now() + HOUR,
    )


class Pass2Base(Base):
    def open_list(self, user=None, query_string="connection=offline"):
        self.client.force_login(user or self.admin_a)
        return self.client.get(f"{reverse('deployment')}?{query_string}")

    def attention_rows(self, user=None):
        """[(row text, href, link label)] exactly as the Admin reads the Needs attention list."""
        page = self.dashboard(user).content.decode()
        found = re.findall(r'<li[^>]*><span>([^<]*)</span><a [^>]*class="go" href="([^"]+)">([^<]+)</a></li>', page)
        return [(html.unescape(text), html.unescape(href), label) for text, href, label in found]

    def disconnected(self, user=None):
        for text, _, _ in self.attention_rows(user):
            match = re.match(r"(\d+) devices? with status Device offline", text)
            if match:
                return int(match.group(1))
        return 0


class EveryRowOpensTheListItNamesTests(Pass2Base):
    def setUp(self):
        MonitoringPolicy.objects.create(organization=self.org_a, enabled=False)
        owner = self.person("Olive Owner")
        off_pc(owner, "OFF-PLAIN")
        off_pc(owner, "OFF-AND-BROKEN", error="sync_failed")
        off_pc(self.person("Max Manager", Role.MANAGER), "OFF-MANAGER")
        pc(self.admin_a, "ONLINE-BROKEN")
        waiting_request(self.org_a, "ASKING-1")
        waiting_request(self.org_a, "ASKING-2")
        # Another organization's rows must not change any of the numbers.
        other = self.person("Bea Other", organization=self.org_b)
        off_pc(other, "B-OFF")
        pc(other, "B-BROKEN")
        waiting_request(self.org_b, "B-ASKING")

    def test_no_row_only_scrolls_the_dashboard_and_every_link_lands_on_an_existing_place(self):
        rows = self.attention_rows()
        self.assertGreaterEqual(len(rows), 4)
        for text, href, label in rows:
            with self.subTest(row=text):
                path, fragment = urldefrag(href)
                self.assertTrue(path.startswith("/"), f"{label} only jumps within the dashboard: {href}")
                self.assertNotEqual(path.split("?")[0], reverse("dashboard_organization"))
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                if fragment:
                    self.assertContains(response, f'id="{fragment}"')
        self.assertNotIn("Investigate", [label for _, _, label in rows])

    def test_every_show_pcs_row_opens_the_pcs_card_with_as_many_rows_as_it_counts(self):
        # Hand count: 2 requests waiting; offline = PLAIN, AND-BROKEN, MANAGER; errors = AND-BROKEN, ONLINE-BROKEN.
        expected = {
            "waiting for a person to approve": ["ASKING-1", "ASKING-2"],
            "with status Device offline": ["OFF-AND-BROKEN", "OFF-MANAGER", "OFF-PLAIN"],
            "with status Connection failed": ["OFF-AND-BROKEN", "ONLINE-BROKEN"],
        }
        pc_rows = [row for row in self.attention_rows() if row[2] in ("Show PCs waiting for approval", "Show Device offline", "Show Connection failed")]
        for words, names in expected.items():
            with self.subTest(row=words):
                (text, href, _), = [row for row in pc_rows if words in row[0]]
                self.assertEqual(int(text.split()[0]), len(names))
                response = self.client.get(urldefrag(href)[0])
                self.assertEqual(self.names(response), names)
                self.assertContains(response, f"{len(names)} shown")
                card = response.content.decode().split('id="employees"', 1)[1]
                self.assertIn("<h2>PCs</h2>", card.split("<form", 1)[0])


class OfflineCountMatchesListTests(Pass2Base):
    def test_a_pc_still_waiting_for_approval_is_not_a_disconnected_pc(self):
        waiting_request(self.org_a, "NOT-YET-A-PC")
        listed = self.open_list()
        self.assertEqual(self.names(listed), [])
        self.assertNotIn("NOT-YET-A-PC", table_body(listed))
        self.assertEqual(self.disconnected(), 0)

    def test_at_the_exact_edge_of_the_online_window_the_row_and_the_list_still_agree(self):
        frozen = timezone.now()
        edge = timedelta(seconds=settings.DEVICE_ONLINE_SECONDS)
        owner = self.person("Edgar Edge")
        device = off_pc(owner, "EXACT")
        for age in (edge - timedelta(microseconds=1), edge, edge + timedelta(microseconds=1)):
            with self.subTest(age=age), mock.patch("django.utils.timezone.now", return_value=frozen):
                Device.objects.filter(pk=device.pk).update(last_seen_at=frozen - age)
                self.assertEqual(self.disconnected(), len(self.names(self.open_list())))

    def test_a_pc_clock_ahead_of_the_server_is_not_listed_as_disconnected(self):
        off_pc(self.person("Fay Future"), "AHEAD", seen_ago=-HOUR)
        self.assertEqual(self.names(self.open_list()), [])
        self.assertEqual(self.disconnected(), 0)

    def test_a_heartbeat_takes_the_pc_off_the_row_and_the_list(self):
        owner = self.person("Hana Back")
        back = off_pc(owner, "BACK")
        off_pc(owner, "STILL-GONE")
        self.assertEqual(self.disconnected(), 2)
        record_heartbeat(back, HEARTBEAT)
        self.assertEqual(self.names(self.open_list()), ["STILL-GONE"])
        self.assertEqual(self.disconnected(), 1)

    def test_a_revoked_pc_leaves_both(self):
        device = off_pc(self.person("Rex Revoked"), "REVOKE-ME")
        revoke_device(self.admin_a, device)
        self.assertEqual(self.names(self.open_list()), [])
        self.assertEqual(self.disconnected(), 0)

    def test_removed_and_deactivated_people_leave_no_ghost_pc(self):
        removed = self.person("Remy Removed")
        off_pc(removed, "REMOVED-PC")
        stopped = self.person("Dana Deactivated", Role.MANAGER)
        off_pc(stopped, "DEACTIVATED-PC")
        remove_person(self.admin_a, removed)
        set_person_active(self.admin_a, stopped, False)
        listed = self.open_list()
        self.assertEqual(self.names(listed), [])
        self.assertNotIn("Remy Removed", table_body(listed))
        self.assertEqual(self.disconnected(), 0)

    def test_a_transferred_persons_old_pc_is_in_neither_organization(self):
        mover = self.person("Tina Transfer")
        off_pc(mover, "TRANSFER-PC")
        _, code = start_transfer(make_super_admin(), mover.email, self.org_b)
        request = self.client.get("/").wsgi_request
        _, error = complete_transfer(request, mover.email, code)
        self.assertEqual(error, "")
        for admin in (self.admin_a, self.admin_b):
            with self.subTest(admin=admin.email):
                self.assertEqual(self.names(self.open_list(admin)), [])
                self.assertEqual(self.disconnected(admin), 0)

    def test_more_than_two_hundred_offline_pcs_are_not_cut_off(self):
        owner = self.person("Lou Long")
        for number in range(205):
            off_pc(owner, f"LONG-{number:03d}")
        self.assertEqual(len(self.open_list().context["rows"]), 205)
        self.assertEqual(self.disconnected(), 205)

    def test_widening_the_offline_list_did_not_add_other_roles_to_the_other_lists(self):
        off_pc(self.person("Max Manager", Role.MANAGER), "MGR-OFF")
        pc(self.admin_a, "ADMIN-ON", error="")
        off_pc(self.person("Eve Employee"), "EMP-OFF")
        self.assertEqual(self.names(self.open_list(query_string="")), ["EMP-OFF"])
        self.assertEqual(self.names(self.open_list(query_string="connection=connected")), [])
        self.assertEqual(self.names(self.open_list(query_string="connection=online")), ["ADMIN-ON"])
        self.assertEqual(self.names(self.open_list(query_string="connection=offline")), ["EMP-OFF", "MGR-OFF"])


class OfflineListTenantAndInputTests(Pass2Base):
    def setUp(self):
        self.mine = self.person("Amy Mine")
        off_pc(self.mine, "A-OFF")
        self.theirs = self.person("Zed Theirs", organization=self.org_b)
        off_pc(self.theirs, "B-OFF")

    def assertNothingOfB(self, response):
        for secret in ("B-OFF", "Zed Theirs", self.theirs.email):
            self.assertNotIn(secret, table_body(response))

    def test_each_admin_counts_and_lists_only_their_own_pcs(self):
        for admin, expected in ((self.admin_a, ["A-OFF"]), (self.admin_b, ["B-OFF"])):
            with self.subTest(admin=admin.email):
                self.assertEqual(self.names(self.open_list(admin)), expected)
                self.assertEqual(self.disconnected(admin), 1)

    def test_the_same_email_in_another_organization_does_not_bring_its_pc_along(self):
        twin = make_user(self.mine.email, Role.EMPLOYEE, self.org_b, "Amy Elsewhere")
        off_pc(twin, "B-TWIN-PC")
        response = self.open_list(query_string=f"connection=offline&q={self.mine.email}")
        self.assertEqual(self.names(response), ["A-OFF"])
        self.assertNotIn("B-TWIN-PC", response.content.decode())
        self.assertNotIn("Amy Elsewhere", response.content.decode())
        self.assertEqual(self.disconnected(), 1)

    def test_spoofed_owner_parameters_do_not_widen_the_list(self):
        response = self.open_list(query_string=(
            f"connection=offline&organization_id={self.org_b.pk}&organization={self.org_b.pk}"
            f"&employee_id={self.theirs.pk}&user_id={self.theirs.pk}"
        ))
        self.assertEqual(self.names(response), ["A-OFF"])
        self.assertNothingOfB(response)

    def test_odd_filter_values_neither_crash_nor_leak(self):
        for value in ("OFFLINE", "offline%20", "offline'--", "offline,failed", "%00", "x" * 2000):
            with self.subTest(value=value[:20]):
                response = self.open_list(query_string=f"connection={value}")
                self.assertEqual(response.status_code, 200)
                self.assertNothingOfB(response)
        doubled = self.open_list(query_string="connection=failed&connection=offline")
        self.assertEqual(self.names(doubled), ["A-OFF"])
        self.assertNothingOfB(doubled)

    def test_script_text_in_the_search_and_the_pc_name_is_shown_as_text(self):
        payload = '"><script>alert(1)</script>'
        response = self.client_get_search(payload)
        self.assertEqual(self.names(response), [])
        self.assertNotContains(response, "<script>alert(1)")
        off_pc(self.mine, '<img src=x onerror="y()">')
        listed = self.open_list()
        self.assertNotContains(listed, "<img src=x")
        self.assertContains(listed, escape('<img src=x onerror="y()">'))

    def client_get_search(self, text):
        self.client.force_login(self.admin_a)
        return self.client.get(reverse("deployment"), {"connection": "offline", "q": text})

    def test_other_roles_anonymous_and_a_deactivated_admin_get_no_pc(self):
        url = reverse("deployment") + "?connection=offline"
        anonymous = self.client.get(url)
        self.assertEqual(anonymous.status_code, 302)
        self.assertIn(reverse("login"), anonymous["Location"])
        for user in (self.person("Mel Manager", Role.MANAGER), self.mine, make_super_admin()):
            with self.subTest(role=user.role):
                response = self.open_list(user)
                self.assertEqual(response.status_code, 403)
                self.assertNotIn(b"A-OFF", response.content)
        self.client.force_login(self.admin_a)
        User.objects.filter(pk=self.admin_a.pk).update(is_active=False)
        self.assertEqual(self.client.get(url).status_code, 302)


class OfflineListPageTests(Pass2Base):
    def test_every_link_in_an_offline_row_opens_for_the_admin(self):
        off_pc(self.person("Eve Employee"), "E-PC")
        off_pc(self.person("Moe Manager", Role.MANAGER), "M-PC")
        off_pc(self.admin_a, "AD-PC")
        gone = self.person("Ian Inactive")
        off_pc(gone, "I-PC")
        User.objects.filter(pk=gone.pk).update(is_active=False)
        off_pc(make_super_admin(), "ROOT-PC", organization=self.org_a)

        listed = self.open_list()
        self.assertEqual(len(listed.context["rows"]), 5)
        links = re.findall(r'<a href="([^"]+)"', table_body(listed))
        self.assertTrue(links)
        for link in links:
            with self.subTest(link=link):
                self.assertEqual(self.client.get(link).status_code, 200)
        # A Manager or a deactivated person is not shown a monitoring page.
        for name in ("Moe Manager", "Ian Inactive"):
            person = User.objects.get(full_name=name)
            self.assertNotIn(reverse("dashboard_employee", args=[person.pk]), links)

    def test_the_offline_list_offers_no_button_that_changes_data(self):
        waiting = self.person("Will Window")
        off_pc(waiting, "WINDOW-PC")
        SetupWindow.objects.create(organization=self.org_a, user=waiting, expires_at=timezone.now() + HOUR)
        off_pc(self.person("Max Manager", Role.MANAGER), "M-PC")
        body = table_body(self.open_list())
        self.assertNotIn("<form", body)
        self.assertNotIn("<button", body)

    def test_opening_the_dashboard_and_the_list_changes_nothing(self):
        owner = self.person("Ria Readonly")
        device = off_pc(owner, "READ-ONLY-PC")
        start = MonitoringStart.objects.create(
            organization=self.org_a, user=owner, device=device,
            status=MonitoringStart.Status.PENDING, expires_at=timezone.now() - HOUR,
        )
        before = list(Device.objects.values()), MonitoringStart.objects.values().get(pk=start.pk), AuditLog.objects.count()
        self.dashboard()
        self.open_list()
        after = list(Device.objects.values()), MonitoringStart.objects.values().get(pk=start.pk), AuditLog.objects.count()
        self.assertEqual(after, before)

    def test_the_figures_above_the_table_do_not_move_when_the_offline_filter_is_on(self):
        off_pc(self.person("Kim Keeper"), "KIM-PC")
        off_pc(self.person("Mia Manager", Role.MANAGER), "MGR-PC")
        self.person("Nan Nopc")
        plain = self.open_list(query_string="")
        filtered = self.open_list()
        self.assertEqual(filtered.context["summary"], plain.context["summary"])
        self.assertEqual(filtered.context["summary"]["employees"], 2)
        self.assertEqual(filtered.context["summary"]["offline"], 1)

    def test_a_list_that_holds_managers_calls_the_column_person_not_employee(self):
        off_pc(self.person("Mia Manager", Role.MANAGER), "MGR-PC")
        listed = self.open_list()
        self.assertContains(listed, '<th scope="col">Person</th>', html=True)
        self.assertContains(listed, 'data-label="Person"')
        self.assertNotContains(listed, '<th scope="col">Employee</th>', html=True)
