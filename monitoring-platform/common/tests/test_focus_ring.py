"""Keyboard focus ring (UX-131, ui-ux-standard §6: visible focus, UI controls 3:1, both themes).

Django cannot run a browser, so these tests read the stylesheets in the templates. A rule on one
page, or a more specific rule, can beat the shared one, so every `outline` declaration in every
template is checked and not only the shared rule.
"""

import re
from pathlib import Path

from django.test import SimpleTestCase

PROJECT = Path(__file__).resolve().parents[2]
TEMPLATES = PROJECT / "templates"
STATIC_JS = PROJECT / "static" / "js"
BASE_HTML = TEMPLATES / "base.html"

SOLID_RING = re.compile(r"^[23]px solid var\(--c-primary\)$")
LIGHT_THEME = ":root"
DARK_THEME = ':root[data-theme="dark"]'
# Backgrounds a link or button sits on. The ring is drawn outside the control, on one of these.
SURFACES = ["--c-bg", "--c-surface", "--c-surface-2", "--c-nav", "--c-input", "--c-success-bg", "--c-danger-bg"]

# Rules that are not about links or buttons, so UX-131 does not cover them.
NOT_LINKS_OR_BUTTONS = {
    "#main:focus",  # the skip link's target, not a control
    "input:focus, select:focus, textarea:focus",  # form fields have their own border treatment
}
# Each of these has its own test below, so a failure names the control that is broken.
BREADCRUMB = ".crumbs a:hover, .crumbs a:focus-visible"
SKIP_LINK = ".skip-link:focus"
SCREENSHOT_THUMBNAIL = ".shot-thumb:focus-visible"


def stylesheet(path):
    """All the CSS inside a template's <style> blocks, without comments."""
    blocks = re.findall(r"<style[^>]*>(.*?)</style>", path.read_text(encoding="utf-8"), re.S)
    return re.sub(r"/\*.*?\*/", "", "\n".join(blocks), flags=re.S)


def rules(css):
    """(selector, {property: value}) for every rule, including rules inside @media."""
    found = []
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        declarations = {}
        for part in body.split(";"):
            name, colon, value = part.partition(":")
            if colon:
                declarations[name.strip()] = value.strip()
        found.append((" ".join(selector.split()), declarations))
    return found


def all_rules():
    for path in sorted(TEMPLATES.rglob("*.html")):
        for selector, declarations in rules(stylesheet(path)):
            yield path.relative_to(TEMPLATES).as_posix(), selector, declarations


def outline_of(template, wanted_selector):
    """The last outline the given rule declares, or None when it declares none."""
    value = None
    for selector, declarations in rules(stylesheet(TEMPLATES / template)):
        if selector == wanted_selector:
            value = declarations.get("outline", value)
    return value


def theme_token(theme, name):
    for selector, declarations in rules(stylesheet(BASE_HTML)):
        if selector == theme and name in declarations:
            return declarations[name]
    raise AssertionError(f"{name} is not defined in {theme}")


def luminance(hex_colour):
    channels = []
    for i in (1, 3, 5):
        value = int(hex_colour[i : i + 2], 16) / 255
        channels.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(first, second):
    lighter, darker = sorted((luminance(first), luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


class SharedFocusRingTests(SimpleTestCase):
    def shared_rules_for(self, control):
        return [
            declarations
            for selector, declarations in rules(stylesheet(BASE_HTML))
            if control in [part.strip() for part in selector.split(",")] and "outline" in declarations
        ]

    def test_link_button_and_preset_end_with_a_solid_3px_primary_ring(self):
        for control in ("a:focus-visible", "button:focus-visible", ".button:focus-visible", ".preset:focus-visible"):
            with self.subTest(control=control):
                found = self.shared_rules_for(control)
                self.assertTrue(found, "no rule gives this control a ring")
                # The last rule with the same selector is the one the browser uses.
                self.assertEqual(found[-1]["outline"], "3px solid var(--c-primary)")

    def test_ring_has_a_gap_so_it_shows_around_a_primary_filled_button(self):
        # A primary ring touching a primary button is 1:1 and cannot be seen.
        for control in ("a:focus-visible", "button:focus-visible", ".button:focus-visible", ".preset:focus-visible"):
            with self.subTest(control=control):
                self.assertEqual(self.shared_rules_for(control)[-1].get("outline-offset"), "2px")

    def test_ring_is_not_limited_to_one_screen_size_or_preference(self):
        css = stylesheet(BASE_HTML)
        before = css[: css.index("button:focus-visible, .button:focus-visible")]
        open_blocks = before.count("{") - before.count("}")
        self.assertEqual(open_blocks, 0, "the shared ring is inside an @media block")

    def test_menu_and_account_summaries_keep_a_solid_ring(self):
        found = self.shared_rules_for("summary:focus-visible")
        self.assertTrue(found)
        self.assertRegex(found[-1]["outline"], SOLID_RING)


class NothingBeatsTheRingTests(SimpleTestCase):
    def test_breadcrumb_link_shows_a_ring(self):
        # `.crumbs a:focus-visible` is more specific than `a:focus-visible`, so its value wins.
        outline = outline_of("base.html", BREADCRUMB)
        if outline is not None:
            self.assertRegex(outline, SOLID_RING, "breadcrumb links override the shared ring")

    def test_skip_link_ring_is_solid_primary(self):
        # `.skip-link:focus` is more specific than `a:focus-visible`, so its value wins.
        outline = outline_of("base.html", SKIP_LINK)
        if outline is not None:
            self.assertRegex(outline, SOLID_RING, "the skip link overrides the shared ring")

    def test_screenshot_thumbnail_button_ring_is_solid_primary(self):
        # `.shot-thumb:focus-visible` is more specific than `button:focus-visible`, so its value wins.
        outline = outline_of("screenshots/list.html", SCREENSHOT_THUMBNAIL)
        if outline is not None:
            self.assertRegex(outline, SOLID_RING, "screenshot thumbnails override the shared ring")

    def test_screenshot_thumbnail_ring_is_not_hidden_by_its_image_or_card(self):
        # Seen in Edge 2026-12-07: an inset outline is painted under the absolutely placed image,
        # and an outside outline is cut off by the card's `overflow: hidden`. A solid colour is not enough.
        page = dict(rules(stylesheet(TEMPLATES / "screenshots" / "list.html")))
        drawn_elsewhere = [
            selector
            for selector in page
            if ".shot-thumb:focus-visible::after" in selector
            or ".shot-thumb:focus-visible " in selector  # a rule that restyles something inside the button
            or ":has(.shot-thumb:focus-visible)" in selector
        ]
        if drawn_elsewhere:
            return
        offset = page.get(SCREENSHOT_THUMBNAIL, {}).get("outline-offset", "2px")
        if offset.startswith("-"):
            self.assertNotEqual(
                page[".shot-thumb img"].get("position"), "absolute", "the image covers the inset ring"
            )
        else:
            self.assertNotEqual(page[".shot-card"].get("overflow"), "hidden", "the card cuts off the ring")

    def test_no_other_rule_in_any_template_weakens_the_ring(self):
        known = NOT_LINKS_OR_BUTTONS | {BREADCRUMB, SKIP_LINK, SCREENSHOT_THUMBNAIL}
        for template, selector, declarations in all_rules():
            if selector in known:
                continue
            with self.subTest(template=template, selector=selector):
                if "outline" in declarations:
                    self.assertRegex(declarations["outline"], SOLID_RING)
                # The longhands can fade or remove the ring without touching `outline`.
                for longhand in ("outline-color", "outline-style", "outline-width"):
                    self.assertNotIn(longhand, declarations)

    def test_no_inline_style_or_script_changes_an_outline(self):
        for path in sorted(TEMPLATES.rglob("*.html")):
            with self.subTest(template=path.name):
                inline = re.findall(r"""style\s*=\s*["'][^"']*outline""", path.read_text(encoding="utf-8"))
                self.assertEqual(inline, [])
        for path in sorted(STATIC_JS.glob("*.js")):
            with self.subTest(script=path.name):
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"\.style\.outline|outline\s*:")


class RingContrastTests(SimpleTestCase):
    def check_theme(self, theme):
        primary = theme_token(theme, "--c-primary")
        for name in SURFACES:
            with self.subTest(surface=name):
                self.assertGreaterEqual(contrast(primary, theme_token(theme, name)), 3.0)

    def test_light_theme_ring_is_3_to_1_on_every_surface(self):
        self.check_theme(LIGHT_THEME)

    def test_dark_theme_ring_is_3_to_1_on_every_surface(self):
        self.check_theme(DARK_THEME)

    def test_no_page_redefines_the_ring_colour(self):
        # A page that sets its own --c-primary would change the ring without touching any outline rule.
        places = [
            (template, selector) for template, selector, declarations in all_rules() if "--c-primary" in declarations
        ]
        self.assertEqual(places, [("base.html", LIGHT_THEME), ("base.html", DARK_THEME)])
