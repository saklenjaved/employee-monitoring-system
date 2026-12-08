"""Warning pills are readable (UX-132, ui-ux-standard §6: text 4.5:1 in both themes).

The Admin dashboard "21 open" pill was 4.43:1 in the light theme. Like test_focus_ring.py these
tests read the stylesheets, and resolve the colours each pill rule really uses.
"""

import re

from django.test import SimpleTestCase

from common.tests.test_focus_ring import (
    DARK_THEME,
    LIGHT_THEME,
    TEMPLATES,
    all_rules,
    contrast,
    rules,
    stylesheet,
    theme_token,
)

PILLS = [("analytics/organization.html", ".attn-count.has"), ("base.html", ".status.wait")]


class WarningPillContrastTests(SimpleTestCase):
    def colour(self, theme, value):
        """A hex colour for `value`. Anything else (color-mix, unknown name) fails the test."""
        token = re.fullmatch(r"var\((--[\w-]+)\)", value)
        if token:
            value = theme_token(theme, token.group(1))
        self.assertRegex(value, r"^#[0-9a-f]{6}$")
        return value

    def check_theme(self, theme):
        for template, wanted in PILLS:
            with self.subTest(pill=wanted):
                merged = {}
                for selector, declarations in rules(stylesheet(TEMPLATES / template)):
                    if selector == wanted:
                        merged.update(declarations)
                text = self.colour(theme, merged["color"])
                tint = self.colour(theme, merged["background"])
                self.assertGreaterEqual(contrast(text, tint), 4.5)

    def test_light_theme_pills_are_4_5_to_1(self):
        self.check_theme(LIGHT_THEME)

    def test_dark_theme_pills_are_4_5_to_1(self):
        self.check_theme(DARK_THEME)

    def test_no_other_rule_recolours_these_pills(self):
        # A more specific rule (a theme override, a page rule) would win over the checked one.
        found = [
            (template, selector)
            for template, selector, declarations in all_rules()
            if (".attn-count.has" in selector or ".status.wait" in selector)
            and ({"color", "background", "background-color"} & set(declarations))
        ]
        self.assertEqual(sorted(found), sorted(PILLS))
