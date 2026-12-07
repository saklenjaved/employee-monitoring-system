"""UX-71: the Employees table on the Admin dashboard can be reached and read.

The scroll box takes keyboard focus and has a name, is not capped at 340 px, keeps the
Employee column in view, and has no "Queued" column that pushed the table off the page.
"""
import re

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.tests.test_dashboards import DashboardTestCase


class EmployeeScrollBoxTests(DashboardTestCase):
    def page_text(self):
        page = self.get(self.admin_a, "dashboard_organization")
        self.assertEqual(page.status_code, 200)
        return page.content.decode()

    def scroll_box(self, html):
        tags = re.findall(r'<div[^>]*class="table-wrap emp-scroll"[^>]*>', html)
        self.assertEqual(len(tags), 1)
        return tags[0]

    def table(self, html):
        start = html.index('<table class="live-table">')
        return html[start:html.index("</table>", start)]

    def test_box_takes_keyboard_focus_and_has_a_name(self):
        tag = self.scroll_box(self.page_text())
        self.assertIn('tabindex="0"', tag)
        self.assertIn('role="region"', tag)
        self.assertIn('aria-labelledby="employees-title"', tag)

    def test_box_has_an_id_so_focus_survives_the_30_second_refresh(self):
        # HTMX puts focus back after a swap only on an element that has an id.
        self.assertIn('id="emp-scroll"', self.scroll_box(self.page_text()))

    def test_box_is_not_capped_in_height_and_shows_focus(self):
        html = self.page_text()
        self.assertRegex(html, r"\.emp-scroll \{[^}]*max-height: none")
        self.assertRegex(html, r"\.emp-scroll:focus-visible \{[^}]*outline:")

    def test_employee_column_stays_in_view(self):
        html = self.page_text()
        self.assertRegex(
            html,
            r"\.live-table th:first-child, \.live-table td\.live-name \{[^}]*position: sticky; left: 0",
        )

    def test_headers_and_cells_line_up_without_the_queued_column(self):
        table = self.table(self.page_text())
        headers = re.findall(r"<th [^>]*>(.*?)</th>", table)
        self.assertEqual(
            headers,
            ["Employee", "Monitoring", "Agent", "Current window", "Last seen",
             "Application time", "Productive", "Activity"],
        )
        body = table[table.index("<tbody>"):]
        rows = re.findall(r"<tr>(.*?)</tr>", body, re.S)
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(len(re.findall(r"<td[ >]", row)), len(headers))

    def test_empty_row_spans_the_whole_table(self):
        admin = make_user("admin@empty.test", Role.ADMIN, make_org("Empty Org"))
        page = self.get(admin, "dashboard_organization")
        table = self.table(page.content.decode())
        self.assertIn("No employees yet.", table)
        self.assertIn('<td colspan="8"', table)
