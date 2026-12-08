"""UX-105: the 10 second refresh updates the badge, "n open" and the list along with the tiles.

htmx replaces the inside of each element that carries hx-swap-oob, matched by id. These tests apply that to the
page the Admin first opened and check what the Admin would then see.
"""
import re
from html.parser import HTMLParser

from devices.models import PairingRequest
from monitoring.models import MonitoringPolicy

from .test_ux58_attention_rows import Ux58Base, World

SLOTS = ("attn-badge", "attn-state", "attn-body")
VOID = {"br", "hr", "img", "input", "link", "meta", "source", "wbr", "path", "circle", "line", "rect", "polyline"}


class _Inner(HTMLParser):
    """Collects where the inside of each element with an id starts and ends."""

    def __init__(self, html):
        super().__init__(convert_charrefs=False)
        self.html, self.found, self.stack, self.ids = html, {}, [], []
        self.line_starts = [0] + [m.end() for m in re.finditer("\n", html)]
        self.feed(html)

    def _offset(self):
        line, column = self.getpos()
        return self.line_starts[line - 1] + column

    def handle_starttag(self, tag, attrs):
        element_id = dict(attrs).get("id")
        if element_id:
            self.ids.append(element_id)
        if tag not in VOID:
            self.stack.append((tag, element_id, self._offset() + len(self.get_starttag_text())))

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        while self.stack:
            opened, element_id, start = self.stack.pop()
            if opened == tag:
                if element_id:
                    self.found[element_id] = (start, self._offset())
                return

    def inner(self, element_id):
        start, end = self.found[element_id]
        return self.html[start:end]


def squash(html):
    return re.sub(r">\s+<", "><", " ".join(html.split()))


def after_refresh(page, live):
    """The page as the browser shows it once the live response has been swapped in."""
    for element_id in ("live-panel",) + SLOTS:
        new = _Inner(live).inner(element_id) if element_id != "live-panel" else live.split('<span id="attn-badge"')[0]
        old_start, old_end = _Inner(page).found[element_id]
        page = page[:old_start] + new + page[old_end:]
    return page


class LiveAttentionTests(Ux58Base):
    def assert_all_show(self, html, expected):
        label = f"{expected} open" if expected else "All clear"
        self.assertEqual(
            (self.rows(html), self.header_badge(html), self.open_label(html), self.tile(html)),
            (expected, expected or None, label, expected),
        )

    def refresh_matches_a_reload(self, world, page_before, expected):
        shown = after_refresh(page_before, self.live(world))
        self.assert_all_show(shown, expected)
        reloaded = self.page(world)
        for element_id in SLOTS:
            self.assertEqual(squash(_Inner(shown).inner(element_id)), squash(_Inner(reloaded).inner(element_id)))
        return shown

    def test_a_first_problem_appears_everywhere_without_a_reload(self):
        world = World("Calm")
        page = self.page(world)
        self.assert_all_show(page, 0)
        world.pending_approvals(2)
        shown = self.refresh_matches_a_reload(world, page, 1)
        self.assertIn("2 PCs waiting for an employee to approve.", shown)
        self.assertNotIn("Nothing needs your attention", shown)

    def test_the_last_problem_disappears_everywhere_without_a_reload(self):
        world = World("Fixed")
        world.pending_approvals(1)
        page = self.page(world)
        self.assert_all_show(page, 1)
        PairingRequest.objects.all().delete()
        shown = self.refresh_matches_a_reload(world, page, 0)
        self.assertIn("Nothing needs your attention right now.", shown)
        self.assertNotIn("waiting for an employee to approve", shown)

    def test_a_new_row_joins_the_open_ones_and_a_second_refresh_still_works(self):
        world = World("Growing")
        world.pending_approvals(1)
        page = self.page(world)
        MonitoringPolicy.objects.create(organization=world.org, enabled=False)
        once = self.refresh_matches_a_reload(world, page, 2)
        world.error_pcs(3)
        self.refresh_matches_a_reload(world, once, 3)

    def test_the_slots_exist_once_on_the_page_and_only_the_refresh_is_out_of_band(self):
        world = World("Slots")
        world.every_row()
        page, live = self.page(world), self.live(world)
        for element_id in SLOTS:
            self.assertEqual(_Inner(page).ids.count(element_id), 1, element_id)
            self.assertIn(f'id="{element_id}" hx-swap-oob="innerHTML"', live)
        self.assertNotIn("hx-swap-oob", _Inner(page).inner("main") if "main" in _Inner(page).found else page)
        # The panel is not replaced, so one the Admin closed stays closed.
        self.assertNotIn("<details", live)
        self.assertNotIn('id="attention-title"', live)

    def test_every_link_that_is_replaced_has_its_own_id_so_focus_can_return_to_it(self):
        world = World("Focus")
        world.every_row()
        live = self.live(world)
        links = re.findall(r"<a\b[^>]*>", live.split('<span id="attn-badge"')[1])
        ids = [re.search(r'\bid="([^"]+)"', link).group(1) for link in links]
        self.assertEqual(len(links), 10)  # the header badge and nine rows
        self.assertEqual(len(set(ids)), 10)
        self.assertEqual(sorted(ids), sorted(set(_Inner(self.page(world)).ids) & set(ids)))

    def test_the_refresh_holds_only_the_viewers_organization(self):
        quiet, noisy = World("Quiet"), World("Noisy")
        page = self.page(quiet)
        noisy.every_row()
        shown = self.refresh_matches_a_reload(quiet, page, 0)
        self.assertNotIn("waiting for an employee to approve", shown)
