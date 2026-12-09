"""UX-68: on a phone, sort links, text actions and the "Show as table" toggle are at least 44 px high.

Worked from ui-ux-standard section 6 (44 px on touch layouts). The tests read the served CSS of base.html.
"""
import re

from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


def phone_block(css):
    start = css.index("@media (max-width: 640px)")
    return css[start : css.index("/* Messages (shown as toasts) */", start)]


class PhoneTextTargetTests(SimpleTestCase):
    def setUp(self):
        self.css = (Path(settings.BASE_DIR) / "templates" / "base.html").read_text(encoding="utf-8")

    def rule_for(self, selector):
        rules = re.findall(r"([^{}]*%s[^{}]*)\{([^}]*)\}" % re.escape(selector), phone_block(self.css))
        self.assertTrue(rules, "no phone rule for " + selector)
        return rules[-1][1]

    def assert_44(self, selector):
        height = re.search(r"min-height:\s*(\d+)px", self.rule_for(selector))
        self.assertIsNotNone(height, selector)
        self.assertGreaterEqual(int(height.group(1)), 44)

    def test_sort_links_are_44_px(self):
        self.assert_44(".data-table th a")

    def test_empty_state_text_actions_are_44_px(self):
        self.assert_44(".muted a")
        self.assert_44(".empty a")

    def test_card_actions_are_44_px(self):
        self.assert_44(".card-actions a")

    def test_show_as_table_toggle_is_44_px(self):
        self.assert_44(".chart-table summary")

    def test_toggle_keeps_its_disclosure_marker(self):
        # inline-flex would remove the triangle that shows the section can open.
        self.assertIn("list-item", self.rule_for(".chart-table summary"))

    def test_desktop_rules_are_not_changed(self):
        before_phone = self.css[: self.css.index("@media (max-width: 640px)")]
        self.assertNotRegex(before_phone, r"\.muted a[^{]*\{[^}]*min-height")


class PhoneSortLinkTests(PhoneTextTargetTests):
    def test_rules_table_sort_links_are_44_px(self):
        self.assert_44(".rl-table th a")

    def test_sort_links_survive_the_hidden_header_row(self):
        # A header row hidden whole leaves no way to re-order a list on a phone.
        phone = phone_block(self.css)
        self.assertNotRegex(phone, r"\.data-table thead \{\s*display:\s*none")
        self.assertRegex(phone, r"\.data-table th:has\(a\) \{\s*display:\s*block")
