"""UX-224 attacks: break the "PCs with status Start timed out" row and the list it links to.

Written from the ticket, ui-ux-standard 0.1 and 0.3, architecture 5.4 and the tenant, role and audit rules.
The clock, the agent heartbeat and the Admin's click are the real ones. Expected values are hand-worked.
"""
from datetime import timedelta
from unittest import mock

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_super_admin
from audit.models import AuditLog
from devices.models import Device, MonitoringStart
from devices.services import record_heartbeat, revoke_device
from devices.start import request_start
from workforce.services import set_person_active

from .test_error_pc_list_attacks import pc
from .test_ready_to_start_attacks import ready, start
from .test_ux224_timed_out_start import TimedOutStartTests, timed_out
from analytics.tests.helpers import with_fresh_totals

PENDING = MonitoringStart.Status.PENDING
ALL_CLEAR = "Nothing needs your attention"


def heartbeat(device, state="awaiting_start", start_id=None, error=""):
    """What the agent sends, after the serializer."""
    device.refresh_from_db()
    record_heartbeat(device, {
        "agent_version": "0.1.0", "session_type": "console", "queue_depth": 0,
        "monitoring_state": state, "monitoring_start_id": start_id, "last_error_code": error,
    })


class Helpers(TimedOutStartTests):
    """Reuses the builder's helpers without running the builder's tests a second time."""


# Remove the inherited test methods: only the helpers are wanted.
for _name in [name for name in vars(TimedOutStartTests) if name.startswith("test_")]:
    setattr(Helpers, _name, None)
del TimedOutStartTests


@with_fresh_totals
class ClockAndAgentTests(Helpers):
    def test_the_row_appears_at_the_tenth_minute_and_not_a_second_before(self):
        user = self.signed_in("Tom Timeout")
        device = ready(user, "TOM-PC")
        clicked = timezone.now()
        request_start(user, now=clicked)
        for seconds, expected in ((599, 0), (600, 1), (601, 1)):
            with self.subTest(seconds=seconds):
                at = clicked + timedelta(seconds=seconds)
                Device.objects.filter(pk=device.pk).update(last_seen_at=at)
                with mock.patch("django.utils.timezone.now", return_value=at):
                    self.assertEqual(self.count(), expected)
                    self.assertEqual(self.listed(), ["TOM-PC"] if expected else [])

    def test_a_confirmation_that_arrives_too_late_does_not_remove_the_row(self):
        user = self.signed_in("Tom Timeout")
        device = ready(user, "TOM-PC")
        started, _ = request_start(user, now=timezone.now() - timedelta(minutes=11))
        heartbeat(device, "active", started.pk)
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.listed(), ["TOM-PC"])
        self.assertFalse(AuditLog.objects.filter(action="monitoring.started").exists())

    def test_a_confirmation_in_time_never_raises_the_row_even_after_the_ten_minutes(self):
        for state in ("active", "paused_hours", "unsupported_session"):
            with self.subTest(state):
                user = self.signed_in(f"In Time {state}")
                device = ready(user, f"PC-{state}")
                clicked = timezone.now() - timedelta(minutes=11)
                started, _ = request_start(user, now=clicked)
                with mock.patch("django.utils.timezone.now", return_value=clicked + timedelta(minutes=1)):
                    heartbeat(device, state, started.pk)
                Device.objects.filter(pk=device.pk).update(last_seen_at=timezone.now())
                self.assertEqual(self.count(), 0)
                self.assertEqual(self.listed(), [])

    def test_a_pc_that_comes_back_after_a_lost_start_gets_the_row_and_loses_all_clear(self):
        user = self.signed_in("Olga Offline")
        device = ready(user, "OLGA-PC", seen_ago=timedelta(hours=1))
        request_start(user, now=timezone.now() - timedelta(hours=1))
        self.assertNotContains(self.dashboard(), ALL_CLEAR)  # offline: the disconnected row speaks for it
        heartbeat(device)
        page = self.dashboard()
        self.assertContains(page, "1 PC with status Start timed out.")
        self.assertNotContains(page, "device with status Device offline")
        self.assertEqual(self.listed(), ["OLGA-PC"])

    def test_a_pc_that_never_checked_in_with_a_lost_start_is_not_all_clear(self):
        timed_out(ready(self.signed_in("Nina Never"), "NEVER", seen_ago=None))
        page = self.dashboard()
        self.assertNotContains(page, ALL_CLEAR)
        self.assertContains(page, "1 device with status Device offline")

    def test_when_the_agent_error_clears_the_pc_moves_from_the_error_row_to_the_timeout_row(self):
        device = pc(self.signed_in("Erik Error"), "ERIK-PC")
        timed_out(device)
        self.assertEqual(self.count(), 0)
        heartbeat(device, error="")
        page = self.dashboard()
        self.assertEqual(page.context["live"]["timed_out_start_count"], 1)
        self.assertNotContains(page, "with status Connection failed")
        self.assertEqual(page.context["live"]["attention_count"], 1)

    def test_two_lost_starts_in_a_row_on_one_pc_count_as_one(self):
        user = self.signed_in("Tom Timeout")
        ready(user, "TOM-PC")
        request_start(user, now=timezone.now() - timedelta(hours=2))
        request_start(user, now=timezone.now() - timedelta(hours=1))
        self.assertEqual(MonitoringStart.objects.filter(user=user).count(), 2)
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.listed(), ["TOM-PC"])


class TwoPcTests(Helpers):
    def test_two_lost_starts_on_two_pcs_of_one_person_are_two_pcs_on_both_pages(self):
        user = self.signed_in("Two Pcs")
        timed_out(ready(user, "ONE"))
        timed_out(ready(user, "TWO"))
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.listed(), ["ONE", "TWO"])

    def test_a_broken_second_pc_does_not_hide_the_lost_start(self):
        user = self.signed_in("Two Pcs")
        timed_out(ready(user, "OLD"))
        pc(user, "BROKEN", seen_ago=timedelta(minutes=5))
        page = self.dashboard()
        self.assertEqual(page.context["live"]["timed_out_start_count"], 1)
        self.assertContains(page, "1 device with status Connection failed")
        self.assertEqual(self.listed(), ["OLD"])

    def test_another_persons_monitored_pc_does_not_hide_the_lost_start(self):
        timed_out(ready(self.signed_in("Tom Timeout"), "TOM-PC"))
        start(ready(self.signed_in("Anna Active"), "ANNA-PC"), MonitoringStart.Status.CONFIRMED, agent_state="active")
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.listed(), ["TOM-PC"])


class TheAdminCanActTests(Helpers):
    def test_the_person_page_offers_the_button_and_the_click_clears_the_row(self):
        user = self.signed_in("Tom Timeout")
        timed_out(ready(user, "TOM-PC"))
        self.client.force_login(self.admin_a)
        row = self.deployment().context["rows"][0]
        self.assertEqual(row["person_url"], reverse("person_detail", args=[user.pk]))
        action = reverse("admin_monitoring_start", args=[user.pk])
        self.assertContains(self.client.get(row["person_url"]), f'action="{action}"')

        self.client.post(action)
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.listed(), [])
        entry = AuditLog.objects.get(action="monitoring.start_requested")
        self.assertEqual((entry.actor_id, entry.organization_id), (self.admin_a.pk, self.org_a.pk))

    def test_the_linked_page_does_not_tell_the_admin_to_wait_for_a_pc_that_is_connected(self):
        """The dashboard says "Start monitoring again". The page it opens must not say the opposite."""
        timed_out(ready(self.signed_in("Tom Timeout"), "TOM-PC"))
        response = self.deployment()
        self.assertContains(response, "a start was not confirmed in time.")
        self.assertNotContains(response, "wait for the PCs to connect")

    def test_a_broken_pc_seen_more_recently_does_not_take_the_hint_away(self):
        user = self.signed_in("Two Pcs")
        timed_out(ready(user, "OLD", seen_ago=timedelta(minutes=5)))
        pc(user, "BROKEN")
        response = self.deployment()
        self.assertContains(response, "a start was not confirmed in time.")
        self.assertNotContains(response, "wait for the PCs to connect")


class ReadOnlyTests(Helpers):
    def test_looking_at_the_row_and_the_list_changes_no_start_and_writes_no_audit_entry(self):
        timed_out(ready(self.signed_in("Tom Timeout"), "TOM-PC"))
        before = list(MonitoringStart.objects.values_list("pk", "status", "expires_at"))
        audits = AuditLog.objects.count()
        for _ in range(2):
            self.dashboard()
            self.deployment()
        self.assertEqual(list(MonitoringStart.objects.values_list("pk", "status", "expires_at")), before)
        self.assertEqual(AuditLog.objects.count(), audits)

    def test_the_dashboard_queries_do_not_grow_with_the_number_of_lost_starts(self):
        def queries():
            self.client.force_login(self.admin_a)
            with CaptureQueriesContext(connection) as captured:
                self.client.get(reverse("dashboard_organization"))
            return len(captured)

        timed_out(ready(self.signed_in("First One"), "PC-0"))
        queries()  # the first view may fill caches
        one = queries()
        for number in range(1, 6):
            timed_out(ready(self.signed_in(f"More {number}"), f"PC-{number}"))
        self.assertLessEqual(queries(), one)


class LeaversAndRolesTests(Helpers):
    def assert_nowhere(self, admin=None):
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.listed(), [])

    def test_deactivating_then_reactivating_a_person_does_not_bring_the_old_timeout_back(self):
        user = self.signed_in("Gina Gone")
        timed_out(ready(user, "GINA-PC"))
        set_person_active(self.admin_a, user, False)
        self.assert_nowhere()
        set_person_active(self.admin_a, user, True)
        self.assert_nowhere()

    def test_revoking_the_pc_removes_the_row(self):
        device = ready(self.signed_in("Rex Revoked"), "REX-PC")
        timed_out(device)
        revoke_device(self.admin_a, device)
        self.assert_nowhere()

    def test_a_person_who_is_no_longer_an_employee_is_not_asked_about(self):
        user = self.signed_in("Mia Manager")
        timed_out(ready(user, "MIA-PC"))
        User.objects.filter(pk=user.pk).update(role=Role.MANAGER)
        self.assert_nowhere()

    def test_a_pc_left_in_the_other_organization_is_not_shown_to_the_persons_new_admin(self):
        user = self.signed_in("Moe Moved")  # now in organization A
        timed_out(pc(user, "OLD-ORG-PC", error="", organization=self.org_b))
        self.assert_nowhere()
        self.assertNotContains(self.deployment(), "OLD-ORG-PC")
        self.assertEqual(self.deployment(user=self.admin_b).context["rows"], [])

    def test_a_pc_left_in_this_organization_by_a_person_who_moved_is_not_shown(self):
        user = self.signed_in("Mel Moved", organization=self.org_b)
        timed_out(pc(user, "LEFT-PC", error="", organization=self.org_a))
        self.assert_nowhere()
        self.assertNotContains(self.deployment(), "Mel Moved")

    def test_an_organization_id_in_the_address_is_ignored(self):
        timed_out(ready(self.signed_in("Olive Other", organization=self.org_b), "THEIR-PC"))
        response = self.deployment(organization_id=self.org_b.pk, organization=self.org_b.pk)
        self.assertEqual(response.context["rows"], [])
        self.assertNotContains(response, "THEIR-PC")
        self.client.force_login(self.admin_a)
        page = self.client.get(reverse("dashboard_organization"), {"organization_id": self.org_b.pk})
        self.assertEqual(page.context["live"]["timed_out_start_count"], 0)

    def test_the_super_admin_and_a_signed_out_visitor_get_no_list(self):
        timed_out(ready(self.signed_in("Tom Timeout"), "SECRET-PC"))
        response = self.deployment(user=make_super_admin())
        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, "SECRET-PC", status_code=403)
        self.client.logout()
        anonymous = self.client.get(reverse("deployment"), {"connection": "start_timed_out"})
        self.assertEqual(anonymous.status_code, 302)
        self.assertNotIn(b"SECRET-PC", anonymous.content)


class FilterPageTests(Helpers):
    def test_the_filter_stays_selected_and_says_so_when_nothing_matches(self):
        ready(self.signed_in("Rita Ready"), "RITA-PC")
        response = self.deployment()
        self.assertContains(response, '<option value="start_timed_out" selected>Start timed out</option>', html=True)
        self.assertContains(response, "No PCs match your search or filters.")
        self.assertNotContains(response, "RITA-PC")

    def test_a_timed_out_pc_is_not_also_listed_as_ready_to_start(self):
        timed_out(ready(self.signed_in("Tom Timeout"), "TOM-PC"))
        page = self.dashboard()
        self.assertEqual(page.context["live"]["ready_to_start_count"], 0)
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("deployment"), {"connection": "ready_to_start"})
        self.assertEqual(response.context["rows"], [])
