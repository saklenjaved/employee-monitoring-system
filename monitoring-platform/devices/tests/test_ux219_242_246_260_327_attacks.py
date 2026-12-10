"""UX-246: an offline PC whose last start ran out says so, on the Deployment page and on the Admin person page.

The sentence is "The last start ran out. Start again when the PC is online." It appears only for an offline PC
whose last start expired unconfirmed. Plain offline, a start still waiting, an earlier confirmed start, an online
PC, the employee's own dashboard and other organizations never show it. The dashboard keeps counting that PC under
"offline" and never under "Start timed out". Expected values are worked out by hand from the ticket.
"""
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from devices.models import MonitoringStart
from devices.start import request_start

from .test_error_pc_list_attacks import Base
from .test_ready_to_start_attacks import ready, start
from analytics.tests.helpers import with_fresh_totals

SENTENCE = "The last start ran out. Start again when the PC is online."
PLAIN_OFFLINE = "Waiting for the PC to come online."
PENDING = MonitoringStart.Status.PENDING
CONFIRMED = MonitoringStart.Status.CONFIRMED
HOUR = timedelta(hours=1)
LOST = timedelta(seconds=-1)


class Helpers(Base):
    def setUp(self):
        User.objects.filter(organization=self.org_a).update(last_login=timezone.now())

    def employee(self, name, role=Role.EMPLOYEE, organization=None):
        user = self.person(name, role, organization)
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())
        return user

    def offline_ran_out(self, name="Olga Offline", pc_name="OFF-PC", organization=None):
        user = self.employee(name, organization=organization)
        device = ready(user, pc_name, seen_ago=HOUR)
        start(device, PENDING, expires_in=LOST)
        return user, device

    def deployment(self, user=None, **params):
        self.client.force_login(user or self.admin_a)
        return self.client.get(reverse("deployment"), params)

    def person_page(self, person, viewer=None):
        self.client.force_login(viewer or self.admin_a)
        return self.client.get(reverse("person_detail", args=[person.pk]))

    def setup_card(self, person, viewer=None):
        self.client.force_login(viewer or self.admin_a)
        return self.client.get(reverse("person_setup_status", args=[person.pk]))


def escaped(text):
    return text.replace("'", "&#x27;")


class SentenceShowsTests(Helpers):
    def test_the_deployment_page_says_the_start_ran_out_on_the_offline_pc_row(self):
        self.offline_ran_out()
        page = self.deployment()
        self.assertContains(page, SENTENCE, count=1)
        self.assertNotContains(page, PLAIN_OFFLINE)

    def test_the_offline_filter_shows_it_too(self):
        self.offline_ran_out()
        page = self.deployment(connection="offline")
        self.assertContains(page, SENTENCE, count=1)

    def test_the_person_page_says_it(self):
        user, _ = self.offline_ran_out()
        page = self.person_page(user)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, SENTENCE, count=1)
        self.assertContains(page, 'id="start-ran-out"')

    def test_the_live_setup_card_refresh_says_it(self):
        user, _ = self.offline_ran_out()
        self.assertContains(self.setup_card(user), SENTENCE, count=1)

    def test_the_person_page_keeps_the_offline_status_pill(self):
        user, _ = self.offline_ran_out()
        self.assertContains(self.person_page(user), "Device offline")

    def test_only_the_person_with_the_lost_start_gets_the_sentence(self):
        lost_user, _ = self.offline_ran_out("Olga Offline", "LOST")
        plain = self.employee("Pete Plain")
        ready(plain, "PLAIN", seen_ago=HOUR)
        deployment = self.deployment()
        self.assertContains(deployment, SENTENCE, count=1)
        self.assertContains(deployment, PLAIN_OFFLINE, count=1)
        self.assertContains(self.person_page(lost_user), SENTENCE)
        self.assertNotContains(self.person_page(plain), SENTENCE)

    def test_a_never_seen_pc_with_a_lost_start_also_says_it(self):
        user = self.employee("Nina Never")
        start(ready(user, "NEVER", seen_ago=None), PENDING, expires_in=LOST)
        self.assertContains(self.deployment(), SENTENCE, count=1)

    def test_a_second_offline_pc_of_another_owner_with_a_lost_start_is_listed_in_every_owner_view(self):
        self.offline_ran_out("One", "ONE")
        self.offline_ran_out("Two", "TWO")
        self.assertContains(self.deployment(connection="offline"), SENTENCE, count=2)


class SentenceStaysAwayTests(Helpers):
    def test_a_plain_offline_pc_does_not_get_it(self):
        user = self.employee("Pete Plain")
        ready(user, "PLAIN", seen_ago=HOUR)
        self.assertNotContains(self.deployment(), SENTENCE)
        self.assertContains(self.deployment(), PLAIN_OFFLINE)
        self.assertNotContains(self.person_page(user), SENTENCE)
        self.assertNotContains(self.setup_card(user), SENTENCE)

    def test_a_start_still_waiting_for_the_offline_pc_does_not_get_it(self):
        user = self.employee("Wanda Waiting")
        start(ready(user, "WAIT", seen_ago=HOUR), PENDING, expires_in=timedelta(minutes=5))
        self.assertNotContains(self.deployment(), SENTENCE)
        self.assertNotContains(self.person_page(user), SENTENCE)

    def test_an_earlier_confirmed_start_on_an_offline_pc_does_not_get_it(self):
        user = self.employee("Cora Confirmed")
        start(ready(user, "CONF", seen_ago=HOUR), CONFIRMED, expires_in=LOST, agent_state="active")
        self.assertNotContains(self.deployment(), SENTENCE)
        self.assertNotContains(self.person_page(user), SENTENCE)

    def test_an_expired_or_awaiting_record_does_not_get_it(self):
        for status in (MonitoringStart.Status.EXPIRED, MonitoringStart.Status.AWAITING_CONSENT):
            with self.subTest(status):
                MonitoringStart.objects.all().delete()
                user = self.employee(f"Sam {status}")
                start(ready(user, f"PC-{status}", seen_ago=HOUR), status, expires_in=LOST)
                self.assertNotContains(self.deployment(), SENTENCE)
                self.assertNotContains(self.person_page(user), SENTENCE)

    def test_an_online_pc_with_a_lost_start_keeps_its_own_timed_out_wording_not_this_one(self):
        user = self.employee("Tom Timeout")
        start(ready(user, "TOM"), PENDING, expires_in=LOST)
        self.assertNotContains(self.deployment(), SENTENCE)
        page = self.person_page(user)
        self.assertNotContains(page, SENTENCE)
        self.assertContains(page, "The last start ran out before the agent confirmed it.")

    def test_starting_again_removes_the_sentence(self):
        user, _ = self.offline_ran_out()
        request_start(user)
        self.assertNotContains(self.deployment(), SENTENCE)
        self.assertNotContains(self.person_page(user), SENTENCE)

    def test_a_revoked_offline_pc_does_not_get_it(self):
        user = self.employee("Rex Revoked")
        start(ready(user, "REV", seen_ago=HOUR, active=False), PENDING, expires_in=LOST)
        self.assertNotContains(self.deployment(), SENTENCE)
        self.assertNotContains(self.person_page(user), SENTENCE)

    def test_a_person_whose_chosen_pc_is_online_is_not_told_the_other_pc_ran_out(self):
        user = self.employee("Two Pcs")
        start(ready(user, "OLD", seen_ago=HOUR), PENDING, expires_in=LOST)
        ready(user, "NEW")
        self.assertNotContains(self.person_page(user), SENTENCE)

    def test_the_sentence_is_not_in_the_employees_own_dashboard(self):
        user, _ = self.offline_ran_out()
        self.client.force_login(user)
        for name in ("dashboard_employee", "dashboard"):
            try:
                url = reverse(name)
            except Exception:
                continue
            response = self.client.get(url, follow=True)
            self.assertNotContains(response, SENTENCE)
            self.assertNotContains(response, "start-ran-out")

    def test_the_employee_cannot_open_their_admin_person_page(self):
        user, _ = self.offline_ran_out()
        response = self.person_page(user, viewer=user)
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, SENTENCE, status_code=response.status_code)

    def test_the_employee_cannot_read_the_setup_card_either(self):
        user, _ = self.offline_ran_out()
        response = self.setup_card(user, viewer=user)
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, SENTENCE, status_code=response.status_code)


class SentenceAcrossOrganizationsTests(Helpers):
    def test_the_other_organizations_lost_start_never_shows_on_my_deployment_page(self):
        self.offline_ran_out("Eve Elsewhere", "THEIRS", organization=self.org_b)
        page = self.deployment()
        self.assertNotContains(page, SENTENCE)
        self.assertNotContains(page, "THEIRS")

    def test_the_other_organizations_admin_cannot_open_my_person_page_or_card(self):
        user, _ = self.offline_ran_out()
        for response in (self.person_page(user, viewer=self.admin_b), self.setup_card(user, viewer=self.admin_b)):
            self.assertEqual(response.status_code, 404)
            self.assertNotContains(response, SENTENCE, status_code=404)

    def test_each_organization_sees_only_its_own_sentence(self):
        self.offline_ran_out("Mine", "MINE")
        theirs, _ = self.offline_ran_out("Theirs", "THEIRS", organization=self.org_b)
        self.assertContains(self.deployment(), SENTENCE, count=1)
        self.assertContains(self.deployment(user=self.admin_b), SENTENCE, count=1)
        self.assertContains(self.person_page(theirs, viewer=self.admin_b), SENTENCE)

    def test_an_organization_id_in_the_query_does_not_reveal_the_other_organizations_pcs(self):
        self.offline_ran_out("Theirs", "THEIRS", organization=self.org_b)
        page = self.deployment(organization_id=self.org_b.pk, connection="offline")
        self.assertNotContains(page, SENTENCE)

    def test_a_lost_start_row_of_the_other_organization_does_not_mark_my_plain_offline_pc(self):
        mine = self.employee("Pete Plain")
        ready(mine, "PLAIN", seen_ago=HOUR)
        self.offline_ran_out("Theirs", "THEIRS", organization=self.org_b)
        self.assertNotContains(self.person_page(mine), SENTENCE)
        self.assertNotContains(self.deployment(), SENTENCE)


@with_fresh_totals
class DashboardCountUnchangedTests(Helpers):
    def test_the_dashboard_still_counts_it_as_offline_and_not_as_timed_out(self):
        self.offline_ran_out()
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard_organization"))
        live = response.context["live"]
        self.assertEqual(live["timed_out_start_count"], 0)
        self.assertEqual(live["attention_count"], 1)
        self.assertContains(response, "1 device with status Device offline.")
        self.assertNotContains(response, "Start timed out. Start monitoring again.")
        self.assertNotContains(response, SENTENCE)  # the sentence belongs to the Deployment row and the person page

    def test_the_timed_out_filter_still_does_not_list_the_offline_pc(self):
        self.offline_ran_out()
        page = self.deployment(connection="start_timed_out")
        self.assertEqual([row["device_name"] for row in page.context["rows"]], [])

    def test_an_online_timed_out_pc_is_still_counted_as_timed_out(self):
        user = self.employee("Tom Timeout")
        start(ready(user, "TOM"), PENDING, expires_in=LOST)
        self.client.force_login(self.admin_a)
        self.assertEqual(self.client.get(reverse("dashboard_organization")).context["live"]["timed_out_start_count"], 1)
