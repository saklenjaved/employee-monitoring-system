"""UX-240, UX-250, UX-261: one state has one name, in the Admin dashboard row, its link, and the list it opens.

Expected words are written by hand from the tickets, not read back from the code.
"""
import re
from datetime import timedelta

from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from devices.models import MonitoringStart
from devices.start import STATUS_ERROR, STATUS_START_TIMED_OUT, monitoring_status

from .test_error_pc_list_attacks import Base, pc
from .test_ready_to_start_attacks import ready, start

PENDING = MonitoringStart.Status.PENDING
LOST_START = timedelta(seconds=-1)  # a start that expired a second ago


class OneNameTests(Base):
    def setUp(self):
        User.objects.filter(organization=self.org_a).update(last_login=timezone.now())

    def employee(self, name):
        user = self.person(name)
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())
        return user

    def deployment_page(self, user=None, **params):
        self.client.force_login(user or self.admin_a)
        return self.client.get(reverse("deployment"), params)

    def filter_label(self, page, value):
        found = re.search(rf'<option value="{value}"[^>]*>([^<]*)</option>', page.content.decode())
        return found.group(1) if found else None

    def attention_row(self, page, link_id):
        found = re.search(rf'<li[^>]*><span>([^<]*)</span><a id="{link_id}"[^>]*>([^<]*)</a>', page.content.decode())
        return (found.group(1), found.group(2)) if found else (None, None)

    # UX-240: a lost start has its own name; an agent error keeps the other one.

    def test_a_lost_start_reads_start_timed_out_and_an_agent_error_never_does(self):
        lost = ready(self.employee("Tina Timeout"), "LOST-PC")
        start(lost, PENDING, expires_in=LOST_START)
        broken = pc(self.employee("Bert Broken"), "BROKEN-PC")  # agent error code set
        start(broken, PENDING, expires_in=LOST_START)  # its start also ran out; the agent error wins

        self.assertEqual(monitoring_status(lost.user), STATUS_START_TIMED_OUT)
        self.assertEqual(monitoring_status(broken.user), STATUS_ERROR)

    def test_the_deployment_pill_for_a_lost_start_is_not_the_word_error(self):
        start(ready(self.employee("Tina Timeout"), "LOST-PC"), PENDING, expires_in=LOST_START)
        rows = {row["device_name"]: row["monitor_label"] for row in self.deployment_page().context["rows"]}
        self.assertEqual(rows, {"LOST-PC": "Start timed out"})

    def test_the_dashboard_employees_table_says_start_timed_out_for_a_lost_start(self):
        start(ready(self.employee("Tina Timeout"), "LOST-PC"), PENDING, expires_in=LOST_START)
        self.client.force_login(self.admin_a)
        table = self.client.get(reverse("dashboard_organization")).content.decode().split('class="live-name"', 1)[1]
        self.assertIn(">Start timed out</span>", table)
        self.assertNotIn(">Error</span>", table)

    def test_an_agent_error_pc_still_reads_error_and_is_not_in_the_timed_out_list(self):
        pc(self.employee("Bert Broken"), "BROKEN-PC")
        page = self.deployment_page(connection="start_timed_out")
        self.assertEqual(list(page.context["rows"]), [])
        rows = self.deployment_page().context["rows"]
        self.assertEqual([row["monitor_label"] for row in rows], ["Error"])

    def test_the_badge_and_the_filter_use_the_same_words_for_a_lost_start(self):
        badge = render_to_string("devices/_monitoring_badge.html", {"status": "start_timed_out"})
        self.assertIn(">Start timed out</span>", badge)
        self.assertNotIn("agent reported an error", badge)
        error_badge = render_to_string("devices/_monitoring_badge.html", {"status": "error"})
        self.assertIn(">Error</span>", error_badge)
        self.assertEqual(self.filter_label(self.deployment_page(), "start_timed_out"), "Start timed out")

    def test_another_organizations_lost_start_is_not_named_or_counted(self):
        other = ready(self.person("Eve Elsewhere", Role.EMPLOYEE, self.org_b), "EVE-PC")
        start(other, PENDING, expires_in=LOST_START)
        page = self.deployment_page()
        self.assertEqual(list(page.context["rows"]), [])
        self.assertNotContains(self.dashboard(), "Start timed out")

    # UX-261 and UX-240: the row, its link and the filter say the same state name.

    def test_each_dashboard_row_names_the_state_its_filter_names(self):
        start(ready(self.employee("Tina Timeout"), "LOST-PC"), PENDING, expires_in=LOST_START)
        pc(self.employee("Bert Broken"), "BROKEN-PC")
        pc(self.employee("Olly Off"), "OFF-PC", error="", seen_ago=timedelta(days=2))
        page = self.dashboard()
        deployment = self.deployment_page()
        for link_id, value, state in (
            ("attn-go-timed-out", "start_timed_out", "Start timed out"),
            ("attn-go-errors", "failed", "Connection failed"),
            ("attn-go-offline", "offline", "Device offline"),
        ):
            with self.subTest(state=state):
                text, link = self.attention_row(page, link_id)
                self.assertIn(f"with status {state}", text)
                self.assertEqual(link, f"Show {state}")
                self.assertEqual(self.filter_label(deployment, value), state)

    def test_the_old_second_names_are_gone_from_the_dashboard(self):
        start(ready(self.employee("Tina Timeout"), "LOST-PC"), PENDING, expires_in=LOST_START)
        pc(self.employee("Bert Broken"), "BROKEN-PC")
        pc(self.employee("Olly Off"), "OFF-PC", error="", seen_ago=timedelta(days=2))
        page = self.dashboard().content.decode()
        for old in ("disconnected", "reported an error on the last check", "not confirmed in time"):
            self.assertNotIn(old, page)

    def test_each_row_count_equals_the_rows_of_the_list_it_opens(self):
        for number in range(3):
            start(ready(self.employee(f"Lost {number}"), f"LOST-{number}"), PENDING, expires_in=LOST_START)
        text, _ = self.attention_row(self.dashboard(), "attn-go-timed-out")
        self.assertTrue(text.startswith("3 PCs with status Start timed out"), text)
        self.assertEqual(len(self.deployment_page(connection="start_timed_out").context["rows"]), 3)

    # UX-250: the tile, its link, the People filter and the rows say Monitoring active.

    def test_the_people_filter_and_the_dashboard_tile_use_the_same_words(self):
        self.client.force_login(self.admin_a)
        people = self.client.get(reverse("person_list"), {"monitoring": "active"}).content.decode()
        self.assertRegex(people, r'<option value="active" selected>Monitoring active</option>')
        dashboard = self.dashboard().content.decode()
        self.assertIn(">Monitoring active</p>", dashboard)
        self.assertIn(">Show Monitoring active</a>", dashboard)
        for old in ("Being monitored now", "Show monitored people"):
            self.assertNotIn(old, people + dashboard)
