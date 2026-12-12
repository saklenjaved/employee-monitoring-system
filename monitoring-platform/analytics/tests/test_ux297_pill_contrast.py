"""UX-297: small coloured labels on the Rules and Unclassified pages reach 4.5:1 in the light theme.

The ratio is worked out from the colours the CSS declares (tokens from base.html, light theme), so a
future colour change that drops a pill below 4.5:1 fails here.
"""
import re
from pathlib import Path

from django.test import SimpleTestCase

TEMPLATES = Path(__file__).resolve().parents[2] / "templates"


def read(name):
    return (TEMPLATES / name).read_text(encoding="utf-8")


def light_tokens():
    root = re.search(r":root\s*\{(.*?)\n    \}", read("base.html"), re.S).group(1)
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})", root))


def to_rgb(hex_color):
    return [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]


def luminance(rgb):
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(first, second):
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def resolve(value, tokens):
    """A colour written as #hex or var(--token), as an rgb list."""
    value = value.strip()
    token = re.fullmatch(r"var\((--[\w-]+)\)", value)
    return to_rgb(tokens[token.group(1)] if token else value)


def background(value, tokens):
    """A plain colour or color-mix(in srgb, <colour> N%, <colour>), as an rgb list."""
    mix = re.fullmatch(r"color-mix\(in srgb,\s*(\S+)\s+(\d+)%,\s*(.+)\)", value.strip())
    if not mix:
        return resolve(value, tokens)
    top, share, base = resolve(mix.group(1), tokens), int(mix.group(2)) / 100, resolve(mix.group(3), tokens)
    return [round(t * share + b * (1 - share)) for t, b in zip(top, base)]


def label_rules(template, prefixes):
    """Yield (selector, text colour, background) for each CSS rule of the labels that sets both."""
    css = read(template)
    for selector, body in re.findall(r"^\s*([.\w\- ]+)\s*\{([^}]*)\}", css, re.M):
        if not selector.strip().startswith(prefixes):
            continue
        color = re.search(r"(?<![-\w])color:\s*([^;]+);", body)
        fill = re.search(r"background:\s*([^;]+);", body)
        if color and fill:
            yield selector.strip(), color.group(1), fill.group(1)


class PillContrastTests(SimpleTestCase):
    def check(self, template, prefixes, expected_count):
        tokens = light_tokens()
        rules = list(label_rules(template, prefixes))
        self.assertEqual(len(rules), expected_count, "a label rule was added or removed: update this test")
        for selector, color, fill in rules:
            ratio = contrast(resolve(color, tokens), background(fill, tokens))
            self.assertGreaterEqual(ratio, 4.5, "%s in %s is %.2f:1" % (selector, template, ratio))

    def test_shared_type_and_scope_labels(self):
        # UX-4: both pages use the shared .status.muted and .status.info instead of their own pills.
        self.check("base.html", (".status.muted", ".status.info"), 2)

    def test_category_badges_in_the_rules_table(self):
        # UX-4: the rules table uses the shared category badges, whose text must reach 4.5:1 on each fill.
        tokens = light_tokens()
        css = read("base.html")
        text = re.search(r'\.badge\[class\*="cat-"\], \.seg \{ color: (#[0-9a-fA-F]{6})', css).group(1)
        self.assertNotRegex(css, r"\.cat-(productive|unproductive|neutral)\.badge[^{]*\{[^}]*color:", "a badge overrides its colour")
        for category in ("productive", "unproductive", "neutral"):  # the categories a rule can have
            ratio = contrast(to_rgb(text), to_rgb(tokens["--cat-" + category]))
            self.assertGreaterEqual(ratio, 4.5, "%s badge is %.2f:1" % (category, ratio))

    def test_the_two_pages_keep_no_label_colours_of_their_own(self):
        for template in ("productivity/rule_list.html", "analytics/unclassified.html"):
            self.assertEqual(list(label_rules(template, (".rl-pill", ".rl-cat", ".uc-type"))), [])
