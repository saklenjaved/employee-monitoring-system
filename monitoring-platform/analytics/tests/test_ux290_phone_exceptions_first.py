"""UX-290: on a phone the Needs attention panel comes before the key numbers; wider screens keep the tiles first.

Layout cannot be measured in a Django test, so these check the markup and CSS contract that produces it.
Measured live at 375 px on the demo Admin: the panel started at 829 px (below the 812 px first screen) before,
and at 323 px after.
"""
import re

from analytics.tests.test_ux59_attention_links_adversarial import EveryRowBase

PHONE_MAX_PX = 600


class PhoneExceptionsFirstTests(EveryRowBase):
    def page(self):
        return self.dashboard().content.decode()

    def css(self):
        blocks = re.findall(r"<style>(.*?)</style>", self.page(), re.S)
        return next(block for block in blocks if ".dash-first" in block)

    def test_one_wrapper_holds_the_tiles_and_then_the_panel(self):
        page = self.page()
        start = page.index('<div class="dash-first">')
        tiles = page.index('id="live-panel"')
        panel = page.index('class="section attn"')
        overview = page.index('aria-label="Monitoring overview and team performance"')
        # Both sections sit between the wrapper's start and the next page section, tiles first.
        self.assertLess(start, tiles)
        self.assertLess(tiles, panel)
        self.assertLess(panel, overview)
        self.assertRegex(page[panel:overview], r"</section>\s*</div>\s*<section")
        self.assertEqual(page.count('class="section attn"'), 1)

    def test_the_panel_is_not_inside_the_live_refresh_target(self):
        # The tiles refresh with innerHTML every 10 s. If the panel sat inside, the refresh would replace it.
        page = self.page()
        live = re.search(r'<section[^>]*id="live-panel"[^>]*>(.*?)</section>', page, re.S).group(1)
        self.assertNotIn('id="attention-title"', live)
        self.assertEqual(page.count('id="attention-title"'), 1)

    def test_the_wrapper_is_a_column_and_the_reorder_applies_to_phones_only(self):
        css = self.css()
        self.assertRegex(css, r"\.dash-first\s*\{[^}]*display:\s*flex;[^}]*flex-direction:\s*column")
        media = re.search(
            r"@media\s*\(max-width:\s*(\d+)px\)\s*\{\s*\.dash-first\s*>\s*\.attn\s*\{\s*order:\s*-1;\s*\}\s*\}", css
        )
        self.assertIsNotNone(media, "the phone-only order rule is missing")
        self.assertLessEqual(int(media.group(1)), PHONE_MAX_PX)

    def test_no_order_rule_leaks_outside_the_phone_media_query(self):
        css = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^}]*\})*[^{}]*\}", "", self.css())
        self.assertNotRegex(css, r"order:\s*-1")

    def test_the_wrapper_adds_no_second_section_label_or_heading(self):
        page = self.page()
        self.assertEqual(page.count('aria-label="Needs attention"'), 1)
        self.assertEqual(len(re.findall(r"<h1\b", page)), 1)
        self.assertEqual(page.count("<h2 class=\"attn-title\">"), 1)

    def test_the_live_refresh_still_carries_no_wrapper(self):
        live = self.client.get("/dashboard/live/").content.decode()
        self.assertNotIn("dash-first", live)
