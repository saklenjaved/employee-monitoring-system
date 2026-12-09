"""UX-58 attacks: the attention figure and the "Needs attention" rows must never disagree.

Added beside test_ux58_attention_rows.py, for what it does not reach: which row is counted, another
organization's items inside rows that are already open, one PC that opens three rows, the spoken name of the
badge, page filters, and a PC whose state changes while the page is being built. Expected values are worked out
by hand. The clock and the agent's heartbeat are the only things moved.
"""
import re
from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from analytics import dashboards
from devices.models import Device
from devices.tests.test_error_pc_list_attacks import pc

from .test_ux58_attention_rows import EVERY_ROW_TEXT, HOUR, Ux58Base, World


def row_texts(html):
    """The sentence of each row of the list, in page order."""
    found = re.search(r'<ul class="attn-list">(.*?)</ul>', html, re.S)
    if not found:
        return []
    return [" ".join(text.split()) for text in re.findall(r"<li\b[^>]*>\s*<span>(.*?)</span>", found.group(1), re.S)]


class WhichRowIsCountedTests(Ux58Base):
    """A single row of the right kind, not only "some one row"."""

    def test_the_one_counted_row_is_the_kind_that_was_added(self):
        cases = {
            "Monitoring is turned off": lambda w: w.monitoring_off(),
            "2 PCs waiting for an employee to approve.": lambda w: w.pending_approvals(2),
            "2 monitoring starts not confirmed in time.": lambda w: w.timed_out_starts(2),
            "2 PCs installed, waiting for monitoring to start.": lambda w: w.ready_pcs(2),
            "2 employees activated their accounts but have never signed in": lambda w: w.not_signed_in(2),
            "2 active employees with no connected PC.": lambda w: w.without_pc(2),
            "2 devices disconnected.": lambda w: w.offline_admin_pcs(2),
            "2 devices reported an error": lambda w: w.error_pcs(2),
            "2 unclassified apps or websites": lambda w: w.unclassified(2),
        }
        for start_of_text, add in cases.items():
            with self.subTest(start_of_text):
                world = World(start_of_text[:60])
                add(world)
                page = self.page(world)
                texts = row_texts(page)
                self.assertEqual(len(texts), 1, texts)
                self.assertTrue(texts[0].startswith(start_of_text), texts[0])
                self.assertEqual((self.header_badge(page), self.tile(page)), (1, 1))


class OnePcSeveralRowsTests(Ux58Base):
    def test_one_broken_offline_pc_of_one_employee_is_three_rows_and_the_figure_is_three(self):
        world = World("One bad PC")
        pc(world.person(), "BROKEN", seen_ago=HOUR)
        self.assert_figures(world, 3)  # no connected PC, disconnected, reported an error

    def test_a_pc_that_never_checked_in_is_a_counted_and_listed_row(self):
        world = World("Never seen")
        pc(world.admin, "NEW", error="", seen_ago=None)
        self.assert_figures(world, 1)
        self.assertEqual(row_texts(self.page(world)), ["1 device disconnected."])


class OtherOrganizationTests(Ux58Base):
    def test_open_rows_hold_only_the_viewers_own_items(self):
        # The viewer has one item of every kind. The other organization has 2 to 8 of each.
        mine, theirs = World("Mine"), World("Theirs")
        theirs.every_row()
        mine.monitoring_off()
        mine.pending_approvals(1)
        mine.timed_out_starts(1)
        mine.ready_pcs(1)
        mine.without_pc(1, signed_in=False)
        mine.offline_admin_pcs(1)
        mine.error_pcs(1)
        mine.unclassified(1)
        texts = row_texts(self.page(mine))
        self.assertEqual(len(texts), 9, texts)
        # Monitoring-off has no number. Every other row counts one item of this organization only.
        self.assertEqual([re.match(r"\d+", text).group() for text in texts[1:]], ["1"] * 8)
        self.assert_figures(mine, 9)


class SpokenNameTests(Ux58Base):
    def spoken(self, world):
        return re.search(r'<a class="notif"[^>]*aria-label="([^"]*)"', self.page(world)).group(1)

    def test_one_row_of_many_items_is_spoken_in_the_singular(self):
        world = World("One")
        world.pending_approvals(5)
        self.assertEqual(self.spoken(world), "Attention: 1 item in the Needs attention list")

    def test_two_rows_are_spoken_in_the_plural(self):
        world = World("Two")
        world.pending_approvals(5)
        world.error_pcs(5)
        self.assertEqual(self.spoken(world), "Attention: 2 items in the Needs attention list")


class PageFilterTests(Ux58Base):
    def test_filters_and_presets_on_the_page_change_neither_rows_nor_figures(self):
        world = World("Filtered")
        world.every_row()
        for params in ({"group": "active"}, {"group": "nonsense"}, {"q": "nobody"}, {"preset": "month"},
                       {"start": "not-a-date", "end": ""}):
            with self.subTest(params=params):
                page = self.page(world, **params)
                figures = (len(row_texts(page)), self.header_badge(page), self.open_label(page), self.tile(page))
                self.assertEqual(figures, (9, 9, "9 open", 9))
                self.assertEqual(self.tile(self.live(world, **params)), 9)
        for text in EVERY_ROW_TEXT:
            self.assertIn(text, " ".join(self.page(world, group="active").split()))


class DeactivatedAdminTests(Ux58Base):
    def test_a_deactivated_admin_with_an_open_session_receives_no_figure(self):
        world = World("Former")
        world.every_row()
        self.client.force_login(world.admin)
        User.objects.filter(pk=world.admin.pk).update(is_active=False)
        for name in ("dashboard_live", "dashboard_organization"):
            with self.subTest(name):
                response = self.client.get(reverse(name))
                self.assertIn(response.status_code, (302, 403, 404))
                self.assertNotIn("Attention required", response.content.decode())


class ChangeWhileThePageIsBuiltTests(Ux58Base):
    """The figure and the rows must describe one moment (ui-ux-standard 0.3: one figure, one source).

    `command_center` runs after the figures are counted, so the change is made just before it runs.
    """

    def page_with_change(self, world, change):
        real = dashboards.command_center

        def changed_first(*args, **kwargs):
            change()
            return real(*args, **kwargs)

        with mock.patch.object(dashboards, "command_center", changed_first):
            return self.page(world)

    def assert_page_agrees_with_itself(self, page):
        rows = len(row_texts(page))
        expected_label = f"{rows} open" if rows else "All clear"
        self.assertEqual(
            (self.header_badge(page), self.open_label(page), self.tile(page)),
            (rows or None, expected_label, rows),
            f"the list shows {row_texts(page)}",
        )

    def test_a_pc_that_passes_the_offline_limit_during_the_request_does_not_split_the_figures(self):
        world = World("Edge of offline")
        # Two seconds inside the online limit when the request starts, three seconds outside it later.
        pc(world.admin, "EDGE", error="", seen_ago=timedelta(seconds=settings.DEVICE_ONLINE_SECONDS - 2))
        later = timezone.now() + timedelta(seconds=5)
        clock = mock.patch("django.utils.timezone.now", return_value=later)
        self.addCleanup(mock.patch.stopall)
        self.assert_page_agrees_with_itself(self.page_with_change(world, clock.start))

    def test_a_heartbeat_that_clears_an_error_during_the_request_does_not_split_the_figures(self):
        world = World("Recovering")
        pc(world.admin, "HEALING")

        def heartbeat():
            Device.objects.filter(organization=world.org).update(last_error_code="")

        self.assert_page_agrees_with_itself(self.page_with_change(world, heartbeat))

    def test_a_heartbeat_that_reports_an_error_during_the_request_does_not_split_the_figures(self):
        world = World("Failing")
        pc(world.admin, "FAILING", error="")

        def heartbeat():
            Device.objects.filter(organization=world.org).update(last_error_code="sync_failed")

        self.assert_page_agrees_with_itself(self.page_with_change(world, heartbeat))
