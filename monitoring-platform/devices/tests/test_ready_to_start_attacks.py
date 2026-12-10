"""UX-140 attacks: the "PCs waiting for monitoring to start" count and the list it links to.

The figure must be the same on the Needs attention row, the "Monitoring active" tile and the Deployment filter,
and must count only PCs on which an Admin can usefully click Start monitoring.
"""
from datetime import timedelta

from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from devices.models import Device, MonitoringStart
from devices.start import request_start

from .test_error_pc_list_attacks import Base, pc
from analytics.tests.helpers import with_fresh_totals

LINK = "?connection=ready_to_start#employees"


def ready(user, name, **fields):
    """An online PC with WinAgent and no start: the state this ticket is about."""
    return pc(user, name, error="", **fields)


def start(device, status, expires_in=timedelta(minutes=10), agent_state=""):
    now = timezone.now()
    Device.objects.filter(pk=device.pk).update(monitoring_state=agent_state)
    return MonitoringStart.objects.create(
        organization=device.organization, user=device.user, device=device, status=status,
        expires_at=now + expires_in, authorized_until=now + timedelta(hours=8),
        confirmed_at=now if status == MonitoringStart.Status.CONFIRMED else None,
    )


@with_fresh_totals
class ReadyToStartTests(Base):
    def setUp(self):
        User.objects.filter(organization=self.org_a).update(last_login=timezone.now())

    def signed_in(self, name, role=Role.EMPLOYEE, organization=None):
        user = self.person(name, role, organization)
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())
        return user

    def dashboard(self, **params):
        self.client.force_login(self.admin_a)
        return self.client.get(reverse("dashboard_organization"), params)

    def listed(self, **params):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("deployment"), {"connection": "ready_to_start", **params})
        return sorted(row["device_name"] for row in response.context["rows"])

    def count(self):
        return self.dashboard().context["live"]["ready_to_start_count"]

    def test_a_ready_pc_gets_a_row_no_tile_link_and_is_counted_once_in_the_badge(self):
        ready(self.signed_in("Rita Ready"), "RITA-PC")
        page = self.dashboard()
        self.assertContains(page, "1 PC installed, waiting for monitoring to start.")
        # UX-288: the attention row is the one door; the tile has no second link.
        self.assertNotContains(page, "1 PC waiting to start")
        self.assertContains(page, reverse("deployment") + LINK, count=1)
        self.assertEqual(page.context["live"]["attention_count"], 1)
        self.assertNotContains(page, "Nothing needs your attention")
        self.assertEqual(self.listed(), ["RITA-PC"])

    def test_the_refreshing_tiles_carry_no_ready_link(self):
        ready(self.signed_in("Rita Ready"), "ONE")
        ready(self.signed_in("Ravi Ready"), "TWO")
        self.client.force_login(self.admin_a)
        tiles = self.client.get(reverse("dashboard_live"))
        self.assertNotContains(tiles, "waiting to start")
        self.assertNotContains(tiles, 'id="kpi-ready-link"')
        self.assertContains(tiles, LINK, count=1)  # only the attention row, swapped in with the tiles

    def test_nothing_waiting_shows_no_row_and_no_tile_link(self):
        page = self.dashboard()
        self.assertNotContains(page, "waiting for monitoring to start")
        self.assertNotContains(page, "waiting to start")
        self.assertNotContains(page, LINK)
        self.assertEqual(self.listed(), [])

    def test_only_pcs_an_admin_can_start_are_counted(self):
        stale = timedelta(seconds=settings.DEVICE_ONLINE_SECONDS + 5)
        ready(self.signed_in("Olga Offline"), "OFFLINE", seen_ago=stale)
        ready(self.signed_in("Nils Never"), "NEVER", seen_ago=None)
        pc(self.signed_in("Erik Error"), "ERROR")
        ready(self.signed_in("Rex Revoked"), "REVOKED", active=False)
        ready(self.signed_in("Mia Manager", Role.MANAGER), "MANAGER")
        ready(self.admin_a, "ADMIN")
        gone = self.signed_in("Ina Inactive")
        ready(gone, "INACTIVE")
        User.objects.filter(pk=gone.pk).update(is_active=False)
        confirmed, pending = MonitoringStart.Status.CONFIRMED, MonitoringStart.Status.PENDING
        start(ready(self.signed_in("Ann Active"), "ACTIVE"), confirmed, agent_state="active")
        start(ready(self.signed_in("Pia Paused"), "PAUSED"), confirmed, agent_state="paused_hours")
        start(ready(self.signed_in("Sam Starting"), "STARTING"), pending)
        start(ready(self.signed_in("Liv Late"), "TIMED-OUT"), pending, expires_in=-timedelta(minutes=1))
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.listed(), [])

    def test_a_second_pc_is_not_waiting_while_the_other_is_monitored_or_starting(self):
        cases = (
            ("Ann Active", MonitoringStart.Status.CONFIRMED, "active"),
            ("Pia Paused", MonitoringStart.Status.CONFIRMED, "paused_hours"),
            ("Sam Starting", MonitoringStart.Status.PENDING, ""),
        )
        for name, status, agent_state in cases:
            person = self.signed_in(name)
            start(ready(person, f"{name}-1"), status, agent_state=agent_state)
            ready(person, f"{name}-2")
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.listed(), [])

    def test_two_ready_pcs_of_one_person_are_two_pcs_in_both_places(self):
        person = self.signed_in("Tess Two")
        ready(person, "LAPTOP")
        ready(person, "DESKTOP")
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.listed(), ["DESKTOP", "LAPTOP"])

    def test_clicking_start_takes_the_pc_off_the_count_and_the_list(self):
        person = self.signed_in("Rita Ready")
        ready(person, "RITA-PC")
        request_start(person, actor=self.admin_a)
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.listed(), [])

    def test_search_narrows_the_filtered_list(self):
        ready(self.signed_in("Rita Ready"), "RITA-PC")
        ready(self.signed_in("Ravi Ready"), "RAVI-PC")
        self.assertEqual(self.listed(q="ravi"), ["RAVI-PC"])

    def test_another_organizations_ready_pcs_are_never_counted_or_listed(self):
        theirs = self.signed_in("Bea Secret", organization=self.org_b)
        ready(theirs, "B-SECRET-PC")
        page = self.dashboard(organization_id=self.org_b.pk)
        self.assertEqual(page.context["live"]["ready_to_start_count"], 0)
        self.assertNotContains(page, "waiting to start")
        self.assertEqual(self.listed(organization_id=self.org_b.pk), [])

    def test_the_filter_is_offered_and_shown_as_chosen(self):
        self.client.force_login(self.admin_a)
        page = self.client.get(reverse("deployment"), {"connection": "ready_to_start"})
        self.assertContains(page, '<option value="ready_to_start" selected>Ready to start</option>', html=True)
