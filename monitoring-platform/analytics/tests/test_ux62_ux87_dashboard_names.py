"""UX-62 and UX-87: the Admin dashboard has one name ("Dashboard") and calls people "People".

Hand-worked: Ann and Bob are active employees of org A. The greeting is a line below the heading, not the heading.
"""
import re

from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.tests.test_ux57_adversarial import Ux57TestCase

# Words the glossary replaces with "People" on this page. "Employee" may stay only inside a person's name or a URL.
OLD_WORDS = re.compile(r"Total employees|Add employee|Show employees|Show all employees|>Employees<|scope=\"col\">Employee<")


def visible_text(html):
    html = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


class DashboardNameTests(Ux57TestCase):
    def html(self, name="dashboard_organization"):
        return self.page(reverse(name))

    def test_title_and_heading_both_say_dashboard(self):
        html = self.html()
        self.assertRegex(html, r"<title>\s*Dashboard\b")
        self.assertNotIn("Organization dashboard", html)
        self.assertEqual(re.findall(r"<h1[^>]*>\s*([^<]*?)\s*</h1>", html), ["Dashboard"])

    def test_greeting_is_a_line_under_the_heading_and_uses_the_name_of_the_viewer(self):
        html = self.html()
        self.assertNotRegex(html, r"<h1[^>]*>[^<]*Welcome")
        self.assertRegex(html, r'</h1>\s*<p class="muted">Welcome back, ' + re.escape(self.admin.full_name))

    def test_an_admin_without_a_name_is_greeted_by_email(self):
        bare = make_user("nameless@c.test", Role.ADMIN, make_org("Org C"), "")
        self.client.force_login(bare)
        self.assertIn("Welcome back, nameless@c.test", self.client.get(reverse("dashboard_organization")).content.decode())

    def test_the_greeting_never_shows_another_viewers_name(self):
        self.assertNotIn("Welcome back, " + self.admin_b.full_name, self.html())


class PeopleWordTests(Ux57TestCase):
    def test_no_old_employee_wording_on_the_page_or_the_live_refresh(self):
        for name in ("dashboard_organization", "dashboard_live"):
            with self.subTest(page=name):
                self.assertIsNone(OLD_WORDS.search(self.page(reverse(name))))

    def test_card_heading_action_and_column_say_people(self):
        html = self.page(reverse("dashboard_organization"))
        self.assertRegex(html, r'<h2 id="employees-title">People</h2>')
        self.assertIn('<a class="primary" href="%s">Add person</a>' % reverse("person_create"), html)
        self.assertIn('<th scope="col">Person</th>', html)
        self.assertIn("Active people", self.page(reverse("dashboard_live")))

    def test_the_tile_link_says_active_people_and_is_not_a_second_show_people(self):
        # Needs-attention rows also say "Show people" and open other filters: one text must not mean two lists.
        html = self.page(reverse("dashboard_live"))
        self.assertRegex(html, r'id="kpi-employees-link"[^>]*>Show active people</a>')

    def test_empty_organization_says_no_people_yet_and_offers_add_a_person(self):
        empty = make_org("Empty")
        admin = make_user("admin@empty.test", Role.ADMIN, empty)
        self.client.force_login(admin)
        text = visible_text(self.client.get(reverse("dashboard_organization")).content.decode())
        self.assertIn("No people yet. Add a person to start.", text)
        self.assertNotIn("Add an employee", text)
