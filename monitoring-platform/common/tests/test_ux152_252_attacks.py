"""UX-152 and UX-252 attacks, written from the tickets.

Intent: a control the keyboard focuses, and the #employees jump target, must land more than the 60 px
sticky top bar below the top of the view. No page-wide scroll-padding (UX-150). These tests read the
rendered CSS text. They cannot scroll or paint, so the live behaviour needs a browser check.
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user

TOP_BAR_PX = 60


def strip_comments(html):
    return re.sub(r"/\*.*?\*/", "", html, flags=re.DOTALL)


class ScrollMarginAttacks(TestCase):
    @classmethod
    def setUpTestData(cls):
        org = make_org("Attack Org")
        cls.admin = make_user("admin@attack152.test", Role.ADMIN, org)

    def get(self, name, query=""):
        self.client.force_login(self.admin)
        response = self.client.get(reverse(name) + query, secure=True, follow=True)
        self.assertEqual(response.status_code, 200)
        return strip_comments(response.content.decode())

    def test_the_rule_is_on_every_page_that_uses_the_shell(self):
        for name in ["deployment", "dashboard", "profile"]:
            with self.subTest(page=name):
                self.assertIn(".content :is(a, button", self.get(name))

    def test_the_rule_is_defined_once_not_inside_a_media_query_block(self):
        html = self.get("deployment")
        self.assertEqual(html.count(".content :is("), 1)
        before = html[: html.index(".content :is(")]
        # every "{" opened before the rule must be closed, so the rule is top level
        self.assertEqual(before.count("{"), before.count("}"))

    def test_no_scroll_margin_on_the_top_bar_or_sidebar_or_whole_page(self):
        html = self.get("deployment")
        for selector in [r"\.topbar", r"\.sidebar", r"\bhtml\b", r"\bbody\b", r"\.app-main", r"\*"]:
            rule = re.search(selector + r"[^{}]*\{[^}]*scroll-(margin|padding)", html)
            self.assertIsNone(rule, selector)

    def test_every_scroll_margin_in_a_template_clears_the_top_bar(self):
        found = 0
        for path in Path(settings.BASE_DIR, "templates").rglob("*.html"):
            for value in re.findall(r"scroll-margin-top:\s*(\d+)px", strip_comments(path.read_text(encoding="utf-8"))):
                found += 1
                self.assertGreater(int(value), TOP_BAR_PX, path.name)
        self.assertGreaterEqual(found, 3)

    def test_no_scroll_padding_anywhere_in_templates_or_static_css(self):
        for folder in ["templates", "static"]:
            for path in Path(settings.BASE_DIR, folder).rglob("*"):
                if path.suffix in (".html", ".css"):
                    text = strip_comments(path.read_text(encoding="utf-8"))
                    self.assertNotIn("scroll-padding", text, path.name)

    def test_the_employees_target_exists_once_when_a_filter_is_applied(self):
        for query in ["?connection=online#employees", "?connection=offline", "?connection=nonsense", "?q=<b>x</b>"]:
            with self.subTest(query=query):
                html = self.get("deployment", query.split("#")[0])
                self.assertEqual(html.count('id="employees"'), 1)

    def test_the_employees_target_margin_is_not_only_for_a_filtered_page(self):
        html = self.get("deployment")
        tag = re.search(r'<(\w+)[^>]*\bid="employees"', html).group(1)
        rule = re.search(r"\.content \[id\]:is\(([^)]*)\) \{[^}]*scroll-margin-top:\s*80px", html)
        self.assertIsNotNone(rule)
        self.assertIn(tag, [name.strip() for name in rule.group(1).split(",")])

    def test_the_dashboard_links_into_the_target_that_exists(self):
        html = self.get("dashboard")
        links = re.findall(r'href="([^"?#]*)(\?[^"#]*)?#employees"', html)
        for path, query in links:
            self.assertEqual(path, reverse("deployment"))
        # whichever links this empty org shows, the target page has the matching id
        self.assertIn('id="employees"', self.get("deployment", links[0][1] if links else ""))

    def test_the_sign_in_page_still_renders_without_the_content_rule_breaking_it(self):
        self.client.logout()
        response = self.client.get(reverse("login"), secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("scroll-padding", strip_comments(response.content.decode()))
