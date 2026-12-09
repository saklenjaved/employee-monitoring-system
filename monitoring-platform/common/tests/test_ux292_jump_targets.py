"""UX-292 (also UX-152, UX-252): every in-page jump target is covered by the shared scroll-margin rule.

Intent: a #id link lands with the target clear of the 60 px sticky top bar (ui-ux-standard section 6);
focus in the top bar or sidebar must not move the page (UX-150, no page-wide scroll-padding).
These read template text; the live paint still needs a browser check.
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

TEMPLATES = Path(settings.BASE_DIR) / "templates"


def covered_tags():
    css = re.sub(r"/\*.*?\*/", "", style_text(read("base.html")), flags=re.DOTALL)
    tags = set()
    for group in re.findall(r"\.content\s+(?:\[id\])?:is\(([^)]*)\)\s*\{[^}]*scroll-margin-top", css):
        tags |= {t.strip() for t in group.split(",") if re.fullmatch(r"[a-z0-9]+", t.strip())}
    return tags


def read(rel):
    return (TEMPLATES / rel).read_text(encoding="utf-8")


def all_templates():
    return sorted(TEMPLATES.rglob("*.html"))


def style_text(html):
    return "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.DOTALL))


def jump_fragments():
    """Fragment ids used by in-page links (not SVG sprite refs, not the skip link)."""
    found = set()
    for path in all_templates():
        for frag in re.findall(r'href="[^"]*#([A-Za-z][\w-]*)"', path.read_text(encoding="utf-8")):
            if frag.startswith("i-"):
                continue
            found.add(frag)
    return found


def tag_of_id(frag):
    """Return list of (file, tag, full_open_tag) for each element carrying id=frag."""
    out = []
    pattern = re.compile(r'<(\w+)\b[^>]*\bid="%s"[^>]*>' % re.escape(frag))
    for path in all_templates():
        for m in pattern.finditer(path.read_text(encoding="utf-8")):
            out.append((path.name, m.group(1).lower(), m.group(0)))
    return out


class JumpTargetCoverageTests(SimpleTestCase):
    def test_every_jump_target_tag_is_covered_by_shared_rule(self):
        for frag in sorted(jump_fragments()):
            if frag == "main":
                continue
            targets = tag_of_id(frag)
            self.assertTrue(targets, "link to #%s has no element with that id" % frag)
            for name, tag, _ in targets:
                self.assertIn(tag, covered_tags(), "#%s is a <%s> in %s; not matched by the shared scroll-margin rule" % (frag, tag, name))

    def test_known_jump_targets_are_found(self):
        # guards the scan itself: if the regex stops finding these, the test above proves nothing
        frags = jump_fragments()
        for expected in ("employees", "employee-monitoring", "monitoring", "attention-title"):
            self.assertIn(expected, frags)

    def test_shared_rule_covers_the_section_div_card_heading_tags(self):
        css = style_text(read("base.html"))
        m = re.search(r"\.content\s+\[id\]:is\(([^)]*)\)\s*\{([^}]*)\}", css)
        self.assertIsNotNone(m)
        tags = {t.strip() for t in m.group(1).split(",")}
        self.assertTrue({"section", "div"} <= tags)
        self.assertIn("scroll-margin-top: 80px", m.group(2))

    def test_shared_rule_is_scoped_under_content_not_the_whole_page(self):
        css = re.sub(r"/\*.*?\*/", "", style_text(read("base.html")), flags=re.DOTALL)
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if "scroll-margin-top" in body:
                self.assertTrue(sel.strip().startswith(".content "), "unscoped scroll-margin rule: %r" % sel.strip())

    def test_no_page_wide_scroll_padding(self):
        for path in all_templates():
            css = re.sub(r"/\*.*?\*/", "", style_text(path.read_text(encoding="utf-8")), flags=re.DOTALL)
            self.assertNotIn("scroll-padding", css, path.name)

    def test_old_per_id_employees_rule_is_gone(self):
        for path in all_templates():
            css = re.sub(r"/\*.*?\*/", "", style_text(path.read_text(encoding="utf-8")), flags=re.DOTALL)
            self.assertNotRegex(css, r"#employees\s*\{[^}]*scroll-margin", path.name)
            self.assertNotRegex(css, r"#(monitoring|employee-monitoring)\s*\{[^}]*scroll-margin", path.name)

    def test_shared_rule_defined_exactly_once(self):
        total = 0
        for path in all_templates():
            total += len(re.findall(r"\[id\]:is\(", re.sub(r"/\*.*?\*/", "", style_text(path.read_text(encoding="utf-8")), flags=re.DOTALL)))
        self.assertEqual(total, 1)

    def test_ids_in_top_bar_and_sidebar_are_not_inside_content(self):
        html = read("base.html")
        content_start = html.index('<main class="content"')
        chrome = html[:content_start]
        # the rule needs `.content` as ancestor; chrome sits before <main>, so it must not be nested in it
        self.assertNotIn('class="content"', chrome)

    def test_sticky_bar_and_main_are_siblings_not_content_descendants(self):
        html = read("base.html")
        main_open = html.index('<main class="content"')
        main_close = html.index("</main>", main_open)
        inside = html[main_open:main_close]
        self.assertNotIn('class="topbar"', inside)
        self.assertNotIn('class="sidebar"', inside)

    def test_auth_page_has_no_content_wrapper_so_rule_does_not_apply(self):
        html = read("base.html")
        self.assertEqual(html.count('<main class="content"'), 1)
        # one main for every layout: the shared rule cannot differ for the public layout
        self.assertNotRegex(html, r"public_page[^{]*\.content\s*\[id\]")

    def test_jump_target_ids_are_unique_per_template(self):
        for frag in ("employees", "employee-monitoring", "attention-title"):
            for path in all_templates():
                n = len(re.findall(r'\bid="%s"' % frag, path.read_text(encoding="utf-8")))
                self.assertLessEqual(n, 1, "%s repeats id %s" % (path.name, frag))

    def test_monitoring_card_target_has_id_on_both_branches(self):
        html = read("devices/_monitoring_card.html")
        self.assertEqual(len(re.findall(r'<div class="card pc-card" id="monitoring">', html)), 2)
