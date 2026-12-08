"""UX-151: nothing shows beside the pinned name column of the Admin dashboard Employees table.

These tests read the CSS text. Whether pixels leak at a given screen scale needs a browser.
"""
import re

from analytics.tests.test_dashboards import RANGE, DashboardTestCase


class PinnedColumnEdgeTests(DashboardTestCase):
    def rules(self):
        """(selectors, declarations) for every CSS rule on the page."""
        page = self.get(self.admin_a, "dashboard_organization", **RANGE)
        css = " ".join(re.findall(r"<style>(.*?)</style>", page.content.decode(), re.S))
        css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
        return [
            ([part.strip() for part in rule.group(1).split(",")], rule.group(2))
            for rule in re.finditer(r"([^{}]+)\{([^{}]*)\}", css)
        ]

    def declarations(self, selector):
        return " ".join(body for selectors, body in self.rules() if selector in selectors)

    def test_cells_keep_separate_borders(self):
        table = self.declarations(".live-table")
        self.assertIn("border-collapse: separate", table)
        self.assertIn("border-spacing: 0", table)
        for selectors, body in self.rules():
            if any(".live-table" in selector for selector in selectors):
                self.assertNotIn("border-collapse: collapse", body, selectors)

    def test_pinned_cells_cover_their_left_edge_in_their_own_background_colour(self):
        self.assertIn("-2px 0 0 var(--c-surface)", self.declarations(".live-table td.live-name"))
        # The last rule wins, and the heading row has a different background from the body.
        shadows = re.findall(r"box-shadow: ([^;]+);", self.declarations(".live-table th:first-child"))
        self.assertTrue(shadows[-1].startswith("-2px 0 0 var(--c-bg)"), shadows)

    def test_row_lines_are_drawn_on_cells_because_separate_borders_ignore_row_borders(self):
        self.assertIn("border-bottom: 1px solid var(--c-border)", self.declarations(".live-table td"))
        self.assertIn("border-bottom: 1px solid var(--c-border)", self.declarations(".live-table th"))
