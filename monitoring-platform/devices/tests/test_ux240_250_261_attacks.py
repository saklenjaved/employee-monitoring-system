"""UX-240, UX-250, UX-261 attacks: one state, one name, in the dashboard row, its link, the list and the pill.

Written from the tickets, ui-ux-standard 2 and 0.3, and the tenant and role rules. Expected words are typed by hand.
"""
import re
from datetime import timedelta

from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_super_admin
from devices.models import MonitoringStart
from devices.services import record_heartbeat

from .test_error_pc_list_attacks import Base, pc
from .test_ready_to_start_attacks import ready, start

PENDING = MonitoringStart.Status.PENDING
CONFIRMED = MonitoringStart.Status.CONFIRMED
LOST = timedelta(seconds=-1)
LATER = timedelta(minutes=10)


class Helpers(Base):
    def setUp(self):
        User.objects.filter(organization=self.org_a).update(last_login=timezone.now())

    def employee(self, name, role=Role.EMPLOYEE, organization=None):
        user = self.person(name, role, organization)
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())
        return user

    def deployment(self, user=None, **params):
        self.client.force_login(user or self.admin_a)
        return self.client.get(reverse("deployment"), params)

    def listed(self, **params):
        return sorted(row["device_name"] for row in self.deployment(**params).context["rows"])

    def row_text(self, page, link_id):
        found = re.search(rf'<li[^>]*><span>([^<]*)</span><a id="{link_id}"[^>]*>([^<]*)</a>', page.content.decode())
        return (found.group(1), found.group(2)) if found else (None, None)

    def lost(self, device):
        return start(device, PENDING, expires_in=LOST)

    def monitored(self, device):
        return start(device, CONFIRMED, agent_state="active")


class LostStartVersusAgentErrorTests(Helpers):
    def test_an_agent_error_with_a_lost_start_is_listed_as_failed_and_never_as_timed_out(self):
        broken = pc(self.employee("Bert Broken"), "BROKEN-PC")  # agent error code set
        self.lost(broken)
        self.assertEqual(self.listed(connection="start_timed_out"), [])
        self.assertEqual(self.listed(connection="failed"), ["BROKEN-PC"])
        page = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(self.row_text(page, "attn-go-timed-out"), (None, None))
        self.assertEqual(self.row_text(page, "attn-go-errors")[0], "1 device with status Connection failed.")

    def test_an_agent_error_pill_says_error_not_start_timed_out(self):
        self.lost(pc(self.employee("Bert Broken"), "BROKEN-PC"))
        labels = [row["monitor_label"] for row in self.deployment().context["rows"]]
        self.assertEqual(labels, ["Error"])

    def test_the_error_clearing_moves_the_pc_from_failed_to_timed_out_in_one_heartbeat(self):
        device = pc(self.employee("Bert Broken"), "BROKEN-PC")
        self.lost(device)
        device.refresh_from_db()
        record_heartbeat(device, {
            "agent_version": "0.1.0", "session_type": "console", "queue_depth": 0,
            "monitoring_state": "awaiting_start", "monitoring_start_id": None, "last_error_code": "",
        })
        self.assertEqual(self.listed(connection="failed"), [])
        self.assertEqual(self.listed(connection="start_timed_out"), ["BROKEN-PC"])

    def test_a_pc_that_is_offline_is_neither_timed_out_nor_error_in_the_pill(self):
        device = ready(self.employee("Olly Off"), "OFF-PC", seen_ago=timedelta(days=2))
        self.lost(device)
        self.assertEqual(self.listed(connection="start_timed_out"), [])
        self.assertEqual([r["monitor_label"] for r in self.deployment().context["rows"]], ["Device offline"])

    def test_the_employee_card_and_the_admin_card_name_each_state_by_its_own_words(self):
        timed_out = render_to_string("devices/_monitoring_badge.html", {"status": "start_timed_out"})
        error = render_to_string("devices/_monitoring_badge.html", {"status": "error"})
        self.assertIn("Start timed out", timed_out)
        self.assertNotIn(">Error<", timed_out)
        self.assertIn(">Error<", error)
        self.assertNotIn("Start timed out", error)

    def test_the_person_page_setup_card_tells_the_two_states_apart_and_still_offers_start(self):
        lost_user = self.employee("Tina Timeout")
        self.lost(ready(lost_user, "LOST-PC"))
        broken_user = self.employee("Bert Broken")
        pc(broken_user, "BROKEN-PC")
        self.client.force_login(self.admin_a)
        lost_page = self.client.get(reverse("person_detail", args=[lost_user.pk])).content.decode()
        broken_page = self.client.get(reverse("person_detail", args=[broken_user.pk])).content.decode()
        self.assertIn("The last start ran out before the agent confirmed it.", lost_page)
        self.assertNotIn("The agent reported an error.", lost_page)
        self.assertIn("The agent reported an error.", broken_page)
        self.assertNotIn("ran out before", broken_page)
        for page in (lost_page, broken_page):
            self.assertIn("Start monitoring</button>", page)

    def test_the_employee_dashboard_names_a_lost_start_and_an_error_differently_but_both_need_attention(self):
        lost_user = self.employee("Tina Timeout")
        self.lost(ready(lost_user, "LOST-PC"))
        self.client.force_login(lost_user)
        page = self.client.get(reverse("dashboard_me")).content.decode()
        self.assertIn("Needs attention", page)
        self.assertIn("Start timed out.", page)
        self.assertNotIn("Monitoring not started", page)
        broken = self.employee("Bert Broken")
        pc(broken, "BROKEN-PC")
        self.client.force_login(broken)
        page = self.client.get(reverse("dashboard_me")).content.decode()
        self.assertIn("Needs attention", page)
        self.assertNotIn("Start timed out", page)


class TwoPcsOfOnePersonTests(Helpers):
    def test_a_lost_start_on_one_pc_and_an_error_on_the_other_is_one_of_each(self):
        owner = self.employee("Mona Many")
        self.lost(ready(owner, "LOST-PC"))
        pc(owner, "BROKEN-PC")
        page = self.client.get(reverse("dashboard_organization")) if self.client.force_login(self.admin_a) is None else None
        self.assertEqual(self.listed(connection="start_timed_out"), ["LOST-PC"])
        self.assertEqual(self.listed(connection="failed"), ["BROKEN-PC"])
        self.assertEqual(self.row_text(page, "attn-go-timed-out")[0], "1 PC with status Start timed out. Start monitoring again.")
        self.assertEqual(self.row_text(page, "attn-go-errors")[0], "1 device with status Connection failed.")

    def test_a_lost_start_is_not_asked_about_while_the_other_pc_is_monitored(self):
        owner = self.employee("Mona Many")
        self.lost(ready(owner, "LOST-PC"))
        self.monitored(ready(owner, "GOOD-PC"))
        self.assertEqual(self.listed(connection="start_timed_out"), [])
        page = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(self.row_text(page, "attn-go-timed-out"), (None, None))
        self.assertNotContains(page, "Start timed out")

    def test_a_lost_start_is_not_asked_about_while_the_other_pc_has_a_start_waiting(self):
        owner = self.employee("Mona Many")
        self.lost(ready(owner, "LOST-PC"))
        start(ready(owner, "WAITING-PC"), PENDING, expires_in=LATER)
        self.assertEqual(self.listed(connection="start_timed_out"), [])

    def test_two_lost_starts_on_two_pcs_of_one_person_are_two_pcs_with_plural_words(self):
        owner = self.employee("Mona Many")
        self.lost(ready(owner, "ONE"))
        self.lost(ready(owner, "TWO"))
        self.assertEqual(self.listed(connection="start_timed_out"), ["ONE", "TWO"])
        page = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(self.row_text(page, "attn-go-timed-out")[0], "2 PCs with status Start timed out. Start monitoring again.")

    def test_the_employees_table_row_of_a_person_with_a_lost_start_and_a_monitored_pc_says_monitoring_active(self):
        owner = self.employee("Mona Many")
        self.lost(ready(owner, "LOST-PC"))
        self.monitored(ready(owner, "GOOD-PC"))
        self.client.force_login(self.admin_a)
        table = self.client.get(reverse("dashboard_organization")).content.decode().split('class="live-name"', 1)[1]
        self.assertIn(">Monitoring active</span>", table)
        self.assertNotIn("Start timed out", table)
        self.assertNotIn(">Error</span>", table)


class FilterAndTableTests(Helpers):
    def test_the_timed_out_filter_lists_only_lost_starts_in_my_organization(self):
        self.lost(ready(self.employee("Tina Timeout"), "MINE"))
        self.lost(ready(self.employee("Eve Elsewhere", organization=self.org_b), "THEIRS"))
        ready(self.employee("Rita Ready"), "READY")
        pc(self.employee("Bert Broken"), "BROKEN")
        self.assertEqual(self.listed(connection="start_timed_out"), ["MINE"])
        self.assertEqual(self.listed(connection="start_timed_out", organization_id=self.org_b.pk), ["MINE"])
        self.assertNotContains(self.deployment(connection="start_timed_out"), "THEIRS")

    def test_the_filter_selected_state_and_the_row_pill_use_the_same_words(self):
        self.lost(ready(self.employee("Tina Timeout"), "MINE"))
        page = self.deployment(connection="start_timed_out")
        self.assertContains(page, '<option value="start_timed_out" selected>Start timed out</option>', html=True)
        body = page.content.decode().split("<tbody>", 1)[1].split("</tbody>", 1)[0]
        self.assertEqual(body.count("Start timed out</span>"), 1)
        self.assertNotIn(">Error</span>", body)

    def test_the_other_filter_options_are_not_marked_selected_with_the_timed_out_one(self):
        page = self.deployment(connection="start_timed_out").content.decode()
        self.assertEqual(page.count(" selected>"), 1)

    def test_the_dashboard_employees_table_says_error_for_an_agent_error_and_start_timed_out_for_a_lost_start(self):
        self.lost(ready(self.employee("Aaron Lost"), "LOST-PC"))
        pc(self.employee("Zoe Broken"), "BROKEN-PC")
        self.client.force_login(self.admin_a)
        table = self.client.get(reverse("dashboard_organization")).content.decode().split('class="live-name"', 1)[1]
        self.assertEqual(table.count(">Start timed out</span>"), 1)
        self.assertEqual(table.count(">Error</span>"), 1)

    def test_the_dashboard_table_of_another_organization_never_shows_my_lost_start(self):
        self.lost(ready(self.employee("Tina Timeout"), "MINE"))
        page = self.client.force_login(self.admin_b) or self.client.get(reverse("dashboard_organization"))
        self.assertNotContains(page, "Start timed out")
        self.assertNotContains(page, "Tina Timeout")


class PluralWordsTests(Helpers):
    def dash(self):
        self.client.force_login(self.admin_a)
        return self.client.get(reverse("dashboard_organization"))

    def offline_pcs(self, count):
        for number in range(count):
            pc(self.employee(f"Off Person {number}"), f"OFF-{number}", error="", seen_ago=timedelta(days=2))

    def test_one_of_each_is_singular(self):
        self.lost(ready(self.employee("Tina Timeout"), "LOST"))
        pc(self.employee("Bert Broken"), "BROKEN")
        self.offline_pcs(1)
        page = self.dash()
        self.assertEqual(self.row_text(page, "attn-go-timed-out")[0], "1 PC with status Start timed out. Start monitoring again.")
        self.assertEqual(self.row_text(page, "attn-go-errors")[0], "1 device with status Connection failed.")
        self.assertEqual(self.row_text(page, "attn-go-offline")[0], "1 device with status Device offline.")

    def test_three_of_each_is_plural(self):
        for number in range(3):
            self.lost(ready(self.employee(f"Lost {number}"), f"LOST-{number}"))
            pc(self.employee(f"Broken {number}"), f"BROKEN-{number}")
        self.offline_pcs(3)
        page = self.dash()
        self.assertEqual(self.row_text(page, "attn-go-timed-out")[0], "3 PCs with status Start timed out. Start monitoring again.")
        self.assertEqual(self.row_text(page, "attn-go-errors")[0], "3 devices with status Connection failed.")
        self.assertEqual(self.row_text(page, "attn-go-offline")[0], "3 devices with status Device offline.")

    def test_each_row_count_equals_the_rows_of_the_page_its_link_opens(self):
        for number in range(2):
            self.lost(ready(self.employee(f"Lost {number}"), f"LOST-{number}"))
            pc(self.employee(f"Broken {number}"), f"BROKEN-{number}")
        self.offline_pcs(2)
        for value, count in (("start_timed_out", 2), ("failed", 2), ("offline", 2)):
            with self.subTest(value=value):
                self.assertEqual(len(self.deployment(connection=value).context["rows"]), count)

    def test_zero_shows_no_row_and_the_link_target_is_the_deployment_filter(self):
        page = self.dash()
        for link_id in ("attn-go-timed-out", "attn-go-errors", "attn-go-offline"):
            self.assertEqual(self.row_text(page, link_id), (None, None))
        self.lost(ready(self.employee("Tina Timeout"), "LOST"))
        self.assertContains(self.dash(), reverse("deployment") + "?connection=start_timed_out#employees")

    def test_the_links_use_the_state_name_and_not_the_old_show_pcs_for_these_three_rows(self):
        self.lost(ready(self.employee("Tina Timeout"), "LOST"))
        pc(self.employee("Bert Broken"), "BROKEN")
        self.offline_pcs(1)
        page = self.dash()
        for link_id, text in (
            ("attn-go-timed-out", "Show Start timed out"),
            ("attn-go-errors", "Show Connection failed"),
            ("attn-go-offline", "Show Device offline"),
        ):
            self.assertEqual(self.row_text(page, link_id)[1], text)


class PeopleFilterTests(Helpers):
    def people(self, **params):
        self.client.force_login(self.admin_a)
        return self.client.get(reverse("person_list"), params)

    def test_the_monitoring_filter_option_reads_monitoring_active_and_is_selected_when_chosen(self):
        page = self.people(monitoring="active")
        self.assertContains(page, '<option value="active" selected>Monitoring active</option>', html=True)
        self.assertNotContains(page, "Being monitored now")

    def test_the_option_is_not_selected_without_the_filter(self):
        page = self.people().content.decode()
        self.assertIn('<option value="active">Monitoring active</option>', page)
        self.assertNotIn('<option value="active" selected>', page)

    def test_an_unknown_monitoring_value_selects_nothing_and_does_not_crash(self):
        page = self.people(monitoring="bogus")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn('<option value="active" selected>', page.content.decode())

    def test_the_filter_lists_exactly_the_monitored_people_the_tile_counts(self):
        good = self.employee("Gina Good")
        self.monitored(ready(good, "GOOD"))
        self.lost(ready(self.employee("Tina Timeout"), "LOST"))
        pc(self.employee("Bert Broken"), "BROKEN")
        elsewhere = self.employee("Eve Elsewhere", organization=self.org_b)
        self.monitored(ready(elsewhere, "THEIR-GOOD"))
        page = self.people(monitoring="active")
        self.assertEqual([p.full_name for p in page.context["listing"]["page"]], ["Gina Good"])
        self.assertNotContains(page, "Eve Elsewhere")
        self.assertEqual(page.content.decode().count("Monitoring active</span>"), 1)
        dashboard = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(dashboard.context["live"]["monitoring_active_count"], 1)

    def test_the_dashboard_tile_link_text_and_target(self):
        self.client.force_login(self.admin_a)
        html = self.client.get(reverse("dashboard_organization")).content.decode()
        self.assertRegex(html, r'<a class="kpi-link" id="kpi-monitored-link" href="[^"]*\?monitoring=active">Show Monitoring active</a>')
        self.assertNotIn("Show monitored people", html)

    def test_a_manager_and_an_employee_cannot_open_the_people_list_or_the_deployment_filter(self):
        manager = self.employee("Max Manager", Role.MANAGER)
        worker = self.employee("Wes Worker")
        self.lost(ready(self.employee("Tina Timeout"), "SECRET-PC"))
        for user in (manager, worker):
            self.client.force_login(user)
            for url, params in (
                (reverse("person_list"), {"monitoring": "active"}),
                (reverse("deployment"), {"connection": "start_timed_out"}),
                (reverse("dashboard_organization"), {}),
            ):
                response = self.client.get(url, params)
                self.assertEqual(response.status_code, 403, (user.role, url))
                self.assertNotIn(b"SECRET-PC", response.content)
                self.assertNotIn(b"Tina Timeout", response.content)

    def test_the_super_admin_gets_no_people_or_deployment_data(self):
        self.lost(ready(self.employee("Tina Timeout"), "SECRET-PC"))
        self.client.force_login(make_super_admin())
        for url in (reverse("person_list"), reverse("deployment"), reverse("dashboard_organization")):
            response = self.client.get(url, {"connection": "start_timed_out", "monitoring": "active"})
            self.assertEqual(response.status_code, 403, url)
            self.assertNotIn(b"SECRET-PC", response.content)

    def test_the_csv_export_names_a_monitored_person_monitoring_active(self):
        # UX-250 / ui-ux-standard 0.3: the same state has the same label wherever the Admin reads it.
        self.monitored(ready(self.employee("Gina Good"), "GOOD"))
        self.client.force_login(self.admin_a)
        csv = self.client.get(reverse("dashboard_organization_export")).content.decode()
        self.assertNotIn("Being monitored now", csv)
        self.assertIn("Monitoring active", csv)

    def test_the_showing_line_of_the_dashboard_group_view_uses_monitoring_active(self):
        self.monitored(ready(self.employee("Gina Good"), "GOOD"))
        self.client.force_login(self.admin_a)
        page = self.client.get(reverse("dashboard_organization"), {"group": "active"}).content.decode()
        self.assertNotIn("Being monitored now", page)
