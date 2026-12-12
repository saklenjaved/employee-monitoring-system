"""Attacks on the warning pill fix (UX-132, ui-ux-standard §6: text 4.5:1 in both themes).

test_warning_pill_contrast.py reads the two pill rules by their exact selector. These tests try the
ways the pill could become unreadable while those two rules stay correct: another selector that also
reaches the pill, fading it or a box around it, redefining the colour token, or an inline style.
"""

import re

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from common.tests.test_focus_ring import (
    DARK_THEME,
    LIGHT_THEME,
    STATIC_JS,
    TEMPLATES,
    all_rules,
    rules,
    stylesheet,
)
from monitoring.models import MonitoringPolicy
from analytics.tests.helpers import with_fresh_totals

# The two templates whose rules can reach the dashboard pill.
DASHBOARD_STYLES = ["base.html", "analytics/organization.html"]
# The pill and every box around it. Fading any of them fades the text.
PILL_AND_ITS_BOXES = [".attn-count", ".has", ".attn-summary", ".attn-details", ".attn", ".section", ".status", ".wait"]
FADERS = ["opacity", "filter", "mix-blend-mode", "-webkit-text-fill-color"]


# Everything the pill sits inside, from base.html and the dashboard template. A `span` rule can only
# reach the pill when every ancestor it names is one of these.
PILL_ANCESTORS = {
    "html", "body", "div", "main", "section", "details", "summary", ":root", "#app", "#main",
    ".app", ".app-main", ".content", ".section", ".attn", ".attn-details", ".attn-summary",
}


def compounds(selector_part):
    """The compounds of one selector, without the combinators."""
    return [word for word in selector_part.split() if word not in (">", "+", "~")]


def has_class(compound, name):
    return re.search(re.escape(name) + r"(?![\w-])", compound) is not None


def could_match_the_pill(selector_part):
    words = compounds(selector_part)
    if not words:
        return False
    *ancestors, last = words
    if has_class(last, ".attn-count") or has_class(last, ".has"):
        return True
    if last != "*" and not re.match(r"span(?![\w-])", last):
        return False
    for compound in ancestors:
        names = re.findall(r"[.#]?[\w-]+", re.sub(r"\[.*?\]|::?[\w-]+(\(.*?\))?", "", compound))
        if not set(names) <= PILL_ANCESTORS:
            return False
    return True


class NothingElseReachesThePillTests(SimpleTestCase):
    def test_no_span_or_has_rule_recolours_the_dashboard_pill(self):
        # `.attn-summary span` or `.attn-details .attn-count` is as specific as `.attn-count.has` or more.
        allowed = {".attn-count", ".attn-count.has"}
        for template in DASHBOARD_STYLES:
            for selector, declarations in rules(stylesheet(TEMPLATES / template)):
                if not {"color", "background", "background-color"} & set(declarations):
                    continue
                for part in selector.split(","):
                    if could_match_the_pill(part.strip()):
                        with self.subTest(template=template, selector=selector):
                            self.assertIn(part.strip(), allowed)

    def test_nothing_fades_the_pill_or_a_box_around_it(self):
        for template, selector, declarations in all_rules():
            faders = [name for name in FADERS if name in declarations]
            if not faders:
                continue
            for part in selector.split(","):
                words = compounds(part.strip())
                last = words[-1] if words else ""
                if any(has_class(last, name) for name in PILL_AND_ITS_BOXES):
                    with self.subTest(template=template, selector=selector):
                        self.fail(f"{faders} lowers the contrast of a warning pill")


class WarningTokenTests(SimpleTestCase):
    def test_only_the_two_theme_blocks_define_the_warning_colours(self):
        # A page that sets its own --c-warn or --c-warn-bg changes a pill without touching its rule.
        for token in ("--c-warn", "--c-warn-bg"):
            with self.subTest(token=token):
                places = [
                    (template, selector) for template, selector, declarations in all_rules() if token in declarations
                ]
                self.assertEqual(places, [("base.html", LIGHT_THEME), ("base.html", DARK_THEME)])

    def test_no_inline_style_or_script_sets_the_warning_colours(self):
        for path in sorted(TEMPLATES.rglob("*.html")):
            with self.subTest(template=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertNotRegex(text, r"""style\s*=\s*["'][^"']*--c-warn(-bg)?\s*:""")
        for path in sorted(STATIC_JS.glob("*.js")):
            with self.subTest(script=path.name):
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"--c-warn|attn-count")

    def test_no_pill_carries_an_inline_style(self):
        pill = re.compile(r"""<[^>]*class="[^"]*(?:attn-count|status wait)[^"]*"[^>]*>""")
        for path in sorted(TEMPLATES.rglob("*.html")):
            for tag in pill.findall(path.read_text(encoding="utf-8")):
                with self.subTest(template=path.name, tag=tag):
                    self.assertNotIn("style=", tag)


@with_fresh_totals
class RenderedDashboardPillTests(TestCase):
    """The contrast tests only matter if the dashboard really uses these classes, with words."""

    def setUp(self):
        self.organization = make_org("Pill Org")
        self.admin = make_user("admin@pill.test", Role.ADMIN, self.organization)
        self.client.force_login(self.admin)

    def pill(self):
        page = self.client.get(reverse("dashboard_organization")).content.decode()
        found = re.findall(r'<span class="(attn-count[^"]*)">([^<]*)</span>', page)
        self.assertLessEqual(len(found), 1)
        return found[0] if found else None

    def test_an_open_item_shows_no_pill_because_the_count_lives_in_the_tile(self):
        MonitoringPolicy.objects.create(organization=self.organization, enabled=False)
        self.assertIsNone(self.pill())  # UX-286

    def test_nothing_open_is_not_amber_and_says_all_clear(self):
        self.assertEqual(self.pill(), ("attn-count", "All clear"))
