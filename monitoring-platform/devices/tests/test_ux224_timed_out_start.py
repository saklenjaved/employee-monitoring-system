"""UX-224: a monitoring start that was not confirmed in time must show on the Admin dashboard.

The Needs attention row counts the PCs on which an Admin has to start monitoring again, and links to a
Deployment list of exactly those PCs. Expected values are worked out by hand.
"""
from datetime import timedelta

from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from devices.models import Device, MonitoringStart
from devices.start import request_start

from .test_error_pc_list_attacks import Base, pc
from .test_ready_to_start_attacks import ready, start
from analytics.tests.helpers import with_fresh_totals

PENDING = MonitoringStart.Status.PENDING
LINK = "?connection=start_timed_out#employees"
OTHER_PC = "Monitoring is on or starting on this person&#x27;s other PC."


def timed_out(device):
    return start(device, PENDING, expires_in=-timedelta(seconds=1))


@with_fresh_totals
class TimedOutStartTests(Base):
    def setUp(self):
        User.objects.filter(organization=self.org_a).update(last_login=timezone.now())

    def signed_in(self, name, role=Role.EMPLOYEE, organization=None):
        user = self.person(name, role, organization)
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())
        return user

    def dashboard(self):
        self.client.force_login(self.admin_a)
        return self.client.get(reverse("dashboard_organization"))

    def deployment(self, user=None, **params):
        self.client.force_login(user or self.admin_a)
        return self.client.get(reverse("deployment"), {"connection": "start_timed_out", **params})

    def listed(self, **params):
        return sorted(row["device_name"] for row in self.deployment(**params).context["rows"])

    def count(self):
        return self.dashboard().context["live"]["timed_out_start_count"]

    def test_a_timed_out_start_ends_all_clear_with_a_row_a_link_and_a_badge_count(self):
        timed_out(ready(self.signed_in("Tom Timeout"), "TOM-PC"))
        page = self.dashboard()
        self.assertContains(page, "1 PC with status Start timed out. Start monitoring again.")
        self.assertContains(page, reverse("deployment") + LINK, count=1)
        self.assertEqual(page.context["live"]["attention_count"], 1)
        self.assertContains(page, '<p class="kpi-context">problem to fix</p>')
        self.assertNotContains(page, "Nothing needs your attention")
        self.assertEqual(self.listed(), ["TOM-PC"])
        self.assertContains(self.deployment(), "Start monitoring again from the person&#x27;s page.")

    def test_two_are_counted_as_two_and_the_words_are_plural(self):
        timed_out(ready(self.signed_in("Tom Timeout"), "ONE"))
        timed_out(ready(self.signed_in("Tara Timeout"), "TWO"))
        self.assertContains(self.dashboard(), "2 PCs with status Start timed out.")
        self.assertEqual(self.listed(), ["ONE", "TWO"])
        self.assertEqual(self.listed(q="tara"), ["TWO"])

    def test_the_row_appears_when_the_real_start_passes_its_ten_minutes(self):
        user = self.signed_in("Tom Timeout")
        ready(user, "TOM-PC")
        long_ago = timezone.now() - timedelta(seconds=settings.MONITORING_START_TIMEOUT_SECONDS + 1)
        request_start(user, now=long_ago)
        self.assertEqual(self.count(), 1)

    def test_a_start_still_inside_its_time_is_not_reported(self):
        user = self.signed_in("Tom Timeout")
        ready(user, "TOM-PC")
        request_start(user)
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.listed(), [])

    def test_starting_again_clears_the_row(self):
        user = self.signed_in("Tom Timeout")
        timed_out(ready(user, "TOM-PC"))
        request_start(user)
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.listed(), [])

    def test_a_pc_with_an_agent_error_is_counted_once_as_an_error(self):
        timed_out(pc(self.signed_in("Erik Error"), "BROKEN"))
        page = self.dashboard()
        self.assertEqual(page.context["live"]["timed_out_start_count"], 0)
        self.assertEqual(page.context["live"]["attention_count"], 1)
        self.assertContains(page, "1 device with status Connection failed")
        self.assertEqual(self.listed(), [])

    def test_a_pc_that_went_offline_is_left_to_the_disconnected_row(self):
        timed_out(ready(self.signed_in("Olga Offline"), "OFF", seen_ago=timedelta(hours=1)))
        page = self.dashboard()
        self.assertEqual(page.context["live"]["timed_out_start_count"], 0)
        # One row only: the offline row. The person has a PC, so "no PC set up" does not count them (UX-219).
        self.assertContains(page, "1 device with status Device offline")
        self.assertEqual(page.context["live"]["attention_count"], 1)
        self.assertEqual(self.listed(), [])

    def test_nothing_is_asked_while_the_persons_other_pc_is_monitored_or_waiting(self):
        cases = {
            "active": (MonitoringStart.Status.CONFIRMED, "active", timedelta(0)),
            "paused": (MonitoringStart.Status.CONFIRMED, "paused_hours", timedelta(0)),
            "starting": (PENDING, "", timedelta(0)),
            "requested": (PENDING, "", timedelta(hours=1)),
        }
        for label, (status, agent_state, seen_ago) in cases.items():
            with self.subTest(label):
                MonitoringStart.objects.all().delete()
                Device.objects.all().delete()
                user = self.signed_in(f"Two {label}")
                timed_out(ready(user, "OLD"))
                start(ready(user, "OTHER", seen_ago=seen_ago), status, agent_state=agent_state)
                self.assertEqual(self.count(), 0)
                self.assertEqual(self.listed(), [])
                everything = self.client.get(reverse("deployment"))
                self.assertContains(everything, OTHER_PC)
                self.assertNotContains(everything, "Start monitoring again from")

    def test_a_second_pc_that_is_only_ready_does_not_hide_the_timeout(self):
        user = self.signed_in("Two Pcs")
        timed_out(ready(user, "OLD"))
        ready(user, "SPARE")
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.listed(), ["OLD"])

    def test_inactive_people_and_revoked_pcs_are_not_counted(self):
        gone = self.signed_in("Gina Gone")
        timed_out(ready(gone, "GONE"))
        User.objects.filter(pk=gone.pk).update(is_active=False)
        timed_out(ready(self.signed_in("Rex Revoked"), "REVOKED", active=False))
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.listed(), [])

    def test_another_organization_is_never_counted_or_listed(self):
        theirs = self.signed_in("Olive Other", organization=self.org_b)
        timed_out(ready(theirs, "THEIR-PC"))
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.listed(), [])
        self.assertNotContains(self.deployment(), "THEIR-PC")
        self.assertEqual(
            [r["device_name"] for r in self.deployment(user=self.admin_b).context["rows"]], ["THEIR-PC"]
        )

    def test_managers_and_employees_cannot_open_the_list(self):
        timed_out(ready(self.signed_in("Tom Timeout"), "SECRET-PC"))
        for role in (Role.MANAGER, Role.EMPLOYEE):
            with self.subTest(role):
                response = self.deployment(user=self.signed_in(f"Nosy {role}", role))
                self.assertEqual(response.status_code, 403)
                self.assertNotContains(response, "SECRET-PC", status_code=403)
