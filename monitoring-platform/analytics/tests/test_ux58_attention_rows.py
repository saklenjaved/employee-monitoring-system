"""UX-58: the Admin dashboard's attention figures count the ROWS of "Needs attention", not the items inside them.

Acceptance: the header "Attention" badge, the "n open" label and the "Needs attention" tile (also when the
live endpoint refreshes it) all show the number of rows. Each row keeps its own item count. With no rows the
panel says "All clear". Expected values are worked out by hand and read from the HTML the Admin sees.
"""
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.models import ItemUsageDaily
from devices.models import MonitoringStart, PairingRequest
from devices.tests.test_error_pc_list_attacks import pc
from devices.tests.test_ready_to_start_attacks import ready, start
from monitoring.models import MonitoringPolicy
from monitoring.services import report_zone
from analytics.tests.helpers import with_fresh_totals

HOUR = timedelta(hours=1)


class World:
    """One organization with an Admin. Each method adds the items of one Needs attention row."""

    def __init__(self, name):
        self.org = make_org(name)
        self.admin = make_user(f"admin@{self.org.pk}.test", Role.ADMIN, self.org, f"Admin {name}")
        self.sign_in(self.admin)
        self.made = 0

    def sign_in(self, user):
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())

    def person(self, role=Role.EMPLOYEE, signed_in=True):
        self.made += 1
        user = make_user(f"p{self.made}@{self.org.pk}.test", role, self.org, f"Person {self.made:03d}")
        if signed_in:
            self.sign_in(user)
        return user

    def monitored(self, signed_in=True):
        """An employee whose PC is online and monitored: on its own this raises no row."""
        user = self.person(signed_in=signed_in)
        device = ready(user, f"MON-{self.made}")
        start(device, MonitoringStart.Status.CONFIRMED, agent_state="active")
        return user

    def monitoring_off(self):
        MonitoringPolicy.objects.create(organization=self.org, enabled=False)

    def pending_approvals(self, count):
        for number in range(count):
            PairingRequest.objects.create(
                organization=self.org, poll_token_hash="x" * 64, device_name=f"NEW-{number}",
                os_version="Windows 11", agent_version="0.1.0", expires_at=timezone.now() + HOUR,
            )

    def timed_out_starts(self, count):
        for _ in range(count):
            device = ready(self.person(), f"LATE-{self.made}")
            start(device, MonitoringStart.Status.PENDING, expires_in=-timedelta(seconds=1))

    def ready_pcs(self, count):
        for _ in range(count):
            ready(self.person(), f"READY-{self.made}")

    def not_signed_in(self, count):
        for _ in range(count):
            self.monitored(signed_in=False)

    def without_pc(self, count, signed_in=True):
        for _ in range(count):
            self.person(signed_in=signed_in)

    def offline_admin_pcs(self, count):
        """Disconnected PCs of the Admin, who is not an employee, so only the "with status Device offline" row opens."""
        for number in range(count):
            ready(self.admin, f"AWAY-{number}", seen_ago=HOUR)

    def offline_employees(self, count):
        for _ in range(count):
            ready(self.person(), f"GONE-{self.made}", seen_ago=HOUR)

    def error_pcs(self, count):
        for number in range(count):
            pc(self.admin, f"BROKEN-{number}")

    def unclassified(self, count):
        user = self.monitored()
        for number in range(count):
            ItemUsageDaily.objects.create(
                organization=self.org, user=user, date=timezone.now().astimezone(report_zone()).date(),
                item_type="app", name=f"Mystery{number}.exe", seconds=300,
            )

    def every_row(self):
        """All nine rows. The item counts add up to 1+2+3+4+5+5+6+7+8 = 41."""
        self.monitoring_off()
        self.pending_approvals(2)
        self.timed_out_starts(3)
        self.ready_pcs(4)
        self.without_pc(5, signed_in=False)  # not signed in: 5, and these also have no PC set up: 5
        self.offline_employees(6)            # disconnected: 6. They have a PC, so they are not "no PC set up" (UX-219)
        self.error_pcs(7)
        self.unclassified(8)


# The text each row must keep showing after the change, for the World.every_row() inputs.
EVERY_ROW_TEXT = (
    "Monitoring is turned off, so nothing is being collected.",
    "2 PCs waiting for a person to approve.",
    "3 PCs with status Start timed out.",
    "4 PCs installed, waiting for monitoring to start.",
    "5 people activated their accounts but have never signed in",
    "5 active people with no PC set up.",
    "6 devices with status Device offline.",
    "7 devices with status Connection failed.",
    "8 unclassified apps or websites need a category.",
)


class Ux58Base(TestCase):
    def get(self, user, name, **params):
        self.client.force_login(user)
        return self.client.get(reverse(name), params)

    def page(self, world, **params):
        response = self.get(world.admin, "dashboard_organization", **params)
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def live(self, world, **params):
        response = self.get(world.admin, "dashboard_live", **params)
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def rows(self, html):
        found = re.search(r'<ul class="attn-list">(.*?)</ul>', html, re.S)
        return len(re.findall(r"<li\b", found.group(1))) if found else 0

    def header_badge(self, html):
        """The number in the header "Attention" badge, or None when there is no badge."""
        found = re.search(r'<span class="notif-count">\s*(\d+)\s*</span>', html)
        return int(found.group(1)) if found else None

    def open_label(self, html):
        found = re.search(r'<span class="attn-count[^"]*">\s*([^<]*?)\s*</span>', html)
        return found.group(1) if found else ""  # no bar text while rows are open (UX-286)

    def tile(self, html):
        return int(re.search(r'Needs attention</p>\s*<p class="kpi-value">\s*(\d+)\s*</p>', html).group(1))

    def assert_figures(self, world, expected):
        """All places that show the figure say `expected`, and the list has that many rows."""
        page = self.page(world)
        shown = {
            "rows in the list": self.rows(page),
            "open label": self.open_label(page),
            "tile on the page": self.tile(page),
            "tile from the live refresh": self.tile(self.live(world)),
        }
        self.assertEqual(shown, {
            "rows in the list": expected,
            "open label": "",
            "tile on the page": expected,
            "tile from the live refresh": expected,
        })


@with_fresh_totals
class AllNineRowsTests(Ux58Base):
    @classmethod
    def setUpTestData(cls):
        cls.world = World("Everything")
        cls.world.every_row()

    def test_each_row_still_shows_its_own_item_count(self):
        page = " ".join(self.page(self.world).split())
        for text in EVERY_ROW_TEXT:
            with self.subTest(text):
                self.assertIn(text, page)
        self.assertEqual(self.rows(self.page(self.world)), 9)

    def test_the_header_has_no_second_attention_link_UX_254(self):
        # The tile's "Show the list" link is the one door to the list. The header "Attention" button is gone.
        for page in (self.page(self.world), self.live(self.world)):
            self.assertIsNone(self.header_badge(page))
            self.assertNotIn('id="attn-notif"', page)
            self.assertNotIn('class="notif"', page)

    def test_open_label_shows_nine_rows_not_41_items(self):
        self.assertEqual(self.open_label(self.page(self.world)), "")

    def test_tile_on_the_page_shows_nine_rows_not_47_items(self):
        self.assertEqual(self.tile(self.page(self.world)), 9)

    def test_tile_from_the_live_refresh_shows_nine_rows_not_47_items(self):
        self.assertEqual(self.tile(self.live(self.world)), 9)

    def test_a_date_range_without_data_does_not_change_the_figures(self):
        # The refresh sends no date range, so a range on the page must not make the two tiles differ.
        page = self.page(self.world, start="2026-01-05", end="2026-01-05")
        figures = (self.rows(page), self.open_label(page), self.tile(page))
        self.assertEqual(figures, (9, "", 9))


@with_fresh_totals
class EachRowAloneTests(Ux58Base):
    """Three items of one kind are one row. A row that the count forgets, or counts by items, fails here."""

    def test_each_kind_of_row_with_three_items_counts_as_one(self):
        cases = {
            "pending approvals": lambda w: w.pending_approvals(3),
            "timed-out starts": lambda w: w.timed_out_starts(3),
            "ready to start": lambda w: w.ready_pcs(3),
            "not signed in": lambda w: w.not_signed_in(3),
            "no PC set up": lambda w: w.without_pc(3),
            "with status Device offline": lambda w: w.offline_admin_pcs(3),
            "device errors": lambda w: w.error_pcs(3),
            "unclassified": lambda w: w.unclassified(3),
            "monitoring off": lambda w: w.monitoring_off(),
        }
        for label, add in cases.items():
            with self.subTest(label):
                world = World(label)
                add(world)
                self.assert_figures(world, 1)

    def test_four_people_with_an_offline_pc_are_one_row_not_two(self):
        # UX-219: an offline PC is counted by the offline row only, never also as "no PC set up".
        world = World("Overlap")
        world.offline_employees(4)
        self.assert_figures(world, 1)
        self.assertNotIn("no PC set up", " ".join(self.page(world).split()))

    def test_pcs_of_a_deactivated_employee_and_a_manager_count_by_row_only(self):
        world = World("Odd owners")
        gone = world.person()
        ready(gone, "LEFT-1", seen_ago=HOUR)
        ready(gone, "LEFT-2", seen_ago=HOUR)
        User.objects.filter(pk=gone.pk).update(is_active=False)
        manager = world.person(Role.MANAGER)
        pc(manager, "MGR-1")
        pc(manager, "MGR-2")
        self.assert_figures(world, 2)  # "with status Device offline" and "with status Connection failed"


@with_fresh_totals
class NoRowsTests(Ux58Base):
    def assert_all_clear(self, world):
        page = self.page(world)
        live = self.live(world)
        self.assertEqual(self.rows(page), 0)
        self.assertEqual(self.open_label(page), "All clear")
        self.assertIn("Nothing needs your attention right now.", page)
        self.assertEqual((self.tile(page), self.tile(live)), (0, 0))
        self.assertNotIn("kpi-attn", live)

    def test_an_organization_with_no_employees_is_all_clear(self):
        self.assert_all_clear(World("Empty"))

    def test_a_healthy_organization_is_all_clear(self):
        world = World("Healthy")
        world.monitored()
        world.monitored()
        self.assert_all_clear(world)

    def test_expired_approvals_and_revoked_pcs_open_no_row(self):
        world = World("Stale")
        world.pending_approvals(3)
        PairingRequest.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        pc(world.admin, "REVOKED", seen_ago=HOUR, active=False)
        self.assert_all_clear(world)


@with_fresh_totals
class LiveRefreshTests(Ux58Base):
    def test_the_tile_follows_rows_and_ignores_items_as_things_change(self):
        world = World("Changing")
        world.pending_approvals(1)
        self.assertEqual(self.tile(self.live(world)), 1)
        world.pending_approvals(4)  # same row, more items
        self.assertEqual(self.tile(self.live(world)), 1)
        world.error_pcs(2)  # a second row
        self.assertEqual(self.tile(self.live(world)), 2)
        PairingRequest.objects.all().delete()  # the first row goes
        self.assertEqual(self.tile(self.live(world)), 1)


@with_fresh_totals
class TenantAndRoleTests(Ux58Base):
    @classmethod
    def setUpTestData(cls):
        cls.quiet = World("Quiet")
        cls.noisy = World("Noisy")
        cls.noisy.every_row()

    def test_another_organizations_rows_are_not_counted(self):
        page = self.page(self.quiet)
        self.assertEqual((self.rows(page), self.open_label(page)), (0, "All clear"))
        self.assertEqual((self.tile(page), self.tile(self.live(self.quiet))), (0, 0))

    def test_an_organization_id_in_the_query_is_ignored(self):
        asked = {"organization_id": self.noisy.org.pk, "organization": self.noisy.org.pk}
        self.assertEqual(self.tile(self.live(self.quiet, **asked)), 0)
        self.assertEqual(self.open_label(self.page(self.quiet, **asked)), "All clear")

    def test_other_roles_and_visitors_never_receive_the_figure(self):
        users = {
            "manager": self.noisy.person(Role.MANAGER),
            "employee": self.noisy.person(),
            "super admin": make_super_admin(),
            "visitor": None,
        }
        for label, user in users.items():
            for name in ("dashboard_live", "dashboard_organization"):
                with self.subTest(label=label, url=name):
                    self.client.logout()
                    if user:
                        self.client.force_login(user)
                    response = self.client.get(reverse(name))
                    self.assertIn(response.status_code, (302, 403, 404))
                    self.assertNotIn("Needs attention", response.content.decode())
