"""UX-55: the Admin dashboard does not repeat sidebar items as buttons.

Removed: "Install WinAgent", "Open Employees", "Manage devices", "Manage teams", "Open Screenshots".
Kept: "Add employee" (the one primary action), "Export CSV" and "View an employee's monitoring".
The removed pages still have their one home in the sidebar.
"""
import re

from django.urls import reverse

from analytics.tests.test_dashboards import DashboardTestCase

REMOVED_LABELS = [
    "Install WinAgent</a>",
    ">Open Employees</a>",
    ">Manage devices</a>",
    ">Manage teams</a>",
    ">Open Screenshots",
]


class NoRepeatLinksTests(DashboardTestCase):
    def page(self):
        return self.get(self.admin_a, "dashboard_organization")

    def test_each_repeated_sidebar_link_label_is_gone(self):
        html = self.page().content.decode()
        # "Needs attention" rows link a number to the list it counts (ui-ux-standard §0.1). Those links stay,
        # so the removed buttons are looked for everywhere outside that panel.
        outside_attention = re.sub(r'<ul class="attn-list">.*?</ul>', "", html, flags=re.DOTALL)
        for label in REMOVED_LABELS:
            self.assertNotIn(label, outside_attention)

    def test_add_employee_stays_as_the_primary_action(self):
        page = self.page()
        self.assertContains(page, '<a class="primary" href="%s">Add employee</a>' % reverse("person_create"))

    def test_export_csv_link_stays_and_the_employee_index_link_is_gone(self):
        # UX-88: "View an employee's monitoring" was removed with the employee index.
        page = self.page()
        self.assertContains(page, ">Export CSV</a>")
        self.assertNotContains(page, ">View an employee's monitoring</a>")

    def test_removed_pages_still_have_a_home_in_the_sidebar(self):
        page = self.page()
        for name in ("deployment", "person_list", "team_list", "screenshot_list"):
            self.assertContains(page, 'href="%s"' % reverse(name))

    def test_other_roles_cannot_open_the_admin_dashboard(self):
        response = self.get(self.manager1, "dashboard_organization")
        self.assertEqual(response.status_code, 403)
