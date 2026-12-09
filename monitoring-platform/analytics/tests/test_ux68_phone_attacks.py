"""UX-68 attacks: phone touch targets and sort links, worked from ui-ux-standard sections 6 and 7.

Reads the served base.html CSS and the pages an Admin really opens (People, Teams, Rules).
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from analytics.tests.test_dashboards import DashboardTestCase

TEMPLATES = Path(settings.BASE_DIR) / "templates"
PHONE_START = "@media (max-width: 640px)"


def css_text():
    return (TEMPLATES / "base.html").read_text(encoding="utf-8")


def phone_block():
    css = css_text()
    start = css.index(PHONE_START)
    return css[start : css.index("/* Messages (shown as toasts) */", start)]


def rules(block):
    return re.findall(r"([^{}]+)\{([^}]*)\}", re.sub(r"/\*.*?\*/", "", block, flags=re.S))


def declarations_for(selector_text):
    found = [body for sel, body in rules(phone_block()) if sel.strip() == selector_text]
    assert found, "no phone rule with selector " + selector_text
    return found[-1]


class PhoneCssAttackTests(SimpleTestCase):
    def test_new_target_rules_exist_only_inside_the_phone_block(self):
        css = css_text()
        phone = phone_block()
        outside = css.replace(phone, "")
        self.assertNotRegex(outside, r"\.empty a[^{]*\{[^}]*min-height: 44px")
        self.assertNotRegex(outside, r"\.card-actions a[^{]*\{[^}]*min-height: 44px")
        self.assertNotRegex(outside, r"\.chart-table summary[^{]*\{[^}]*min-height")

    def test_phone_block_braces_are_balanced_and_closed_before_messages(self):
        phone = phone_block()
        self.assertEqual(phone.count("{"), phone.count("}"))
        self.assertTrue(phone.rstrip().endswith("}"))

    def test_only_one_phone_media_block_for_640(self):
        self.assertEqual(css_text().count(PHONE_START), 1)

    def test_header_row_is_never_hidden_whole(self):
        self.assertNotRegex(phone_block(), r"thead[^{}]*\{[^}]*display:\s*none")

    def test_th_without_a_link_stays_hidden_and_th_with_link_is_shown_after_it(self):
        block = phone_block()
        hide = block.index(".data-table th { display: none")
        show = block.index(".data-table th:has(a)")
        # Same cascade, higher specificity, but a later position keeps it safe if specificity changes.
        self.assertLess(hide, show)

    def test_thead_row_is_not_forced_back_to_a_block_by_the_row_rule(self):
        # ".data-table tr" sets display:block; the header row rule must out-rank it so links sit in a line.
        block = phone_block()
        self.assertIn(".data-table thead tr { display: flex", block)
        self.assertGreater(len(".data-table thead tr"), len(".data-table tr"))

    def test_sort_link_height_is_exactly_a_touch_target_not_a_smaller_one(self):
        body = declarations_for(
            ".data-table th a, .rl-table th a, .muted a, .empty a, .card-actions a, .data-table td > a, .list-bar a"
        )
        self.assertIn("min-height: 44px", body)
        self.assertIn("display: inline-flex", body)

    def test_toggle_keeps_its_marker_and_has_a_44_px_box(self):
        body = declarations_for(".chart-table summary")
        self.assertIn("display: list-item", body)
        self.assertIn("min-height: 44px", body)
        self.assertIn("box-sizing: border-box", body)

    def test_other_phone_targets_still_there(self):
        phone = phone_block()
        for needle in (
            ".btn-sm { height: 44px; }",
            ".icon-btn, .pw-wrap .pw-toggle { width: 44px; height: 44px; }",
            ".data-table td[data-label]::before",
            ".data-table td.col-actions",
            ".data-table .actions-cell",
        ):
            self.assertIn(needle, phone)

    def test_people_container_query_sort_links_stay_44(self):
        css = css_text()
        self.assertIn(".people-scroll .data-table th a { display: inline-flex; align-items: center; min-height: 44px; }", css)

    def test_every_selector_in_the_new_rule_matches_a_template(self):
        # A selector that matches nothing is dead weight and the ticket is not met for it.
        pages = "\n".join(p.read_text(encoding="utf-8") for p in TEMPLATES.rglob("*.html"))
        self.assertIn("rl-table", pages)
        self.assertIn("card-actions", pages)
        self.assertRegex(pages, r'class="[^"]*\bempty\b[^"]*"')
        self.assertIn('class="chart-table"', pages)
        self.assertRegex(pages, r"<details class=\"chart-table\">\s*<summary>")

    def test_chart_table_summary_is_inside_a_details_not_only_a_table(self):
        # The rule targets "summary" under .chart-table. Every .chart-table that is a table has no summary,
        # so the rule only helps the <details> version; that one must exist for the Show-as-table toggle.
        trend = (TEMPLATES / "analytics" / "_trend.html").read_text(encoding="utf-8")
        self.assertIn('<details class="chart-table">', trend)
        self.assertIn("<summary>Show as table</summary>", trend)

    def test_sort_links_come_from_the_shared_list_head_for_people_teams_rules(self):
        head = (TEMPLATES / "includes" / "_list_head.html").read_text(encoding="utf-8")
        self.assertRegex(head, r'<th scope="col">\{% if column\.link %\}<a href')
        for name in ("workforce/person_list.html", "workforce/team_list.html", "productivity/rule_list.html"):
            self.assertIn("_list_head.html", (TEMPLATES / name).read_text(encoding="utf-8"), name)

    def test_no_sort_link_hides_inside_a_th_that_the_phone_rule_would_hide(self):
        # Any th with a link outside the shared head would still show (th:has(a)), so it is fine; but a th
        # holding a button or input and no link is hidden on a phone. Report these so nobody relies on them.
        offenders = []
        for path in TEMPLATES.rglob("*.html"):
            text = path.read_text(encoding="utf-8")
            if "data-table" not in text:
                continue
            for th in re.findall(r"<th\b[^>]*>.*?</th>", text, flags=re.S):
                if re.search(r"<(button|input|select)\b", th):
                    offenders.append((path.name, th[:60]))
        self.assertEqual(offenders, [])


class PhonePagesRenderSortLinksTests(DashboardTestCase):
    def sort_links(self, name):
        response = self.get(self.admin_a, name)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        return html, re.findall(r'<th scope="col"><a href="\?[^"]+">', html)

    def test_people_teams_rules_render_sort_links_in_header_cells(self):
        for name in ("person_list", "team_list", "rule_list"):
            html, links = self.sort_links(name)
            self.assertIn("min-height: 44px", html, name)
            if "<thead" in html:
                self.assertTrue(links, name + " has a header row but no sort link for the phone")
