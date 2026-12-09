"""UX-65: the Rules and Unclassified pages use the sidebar names in title, heading and breadcrumb.

The glossary bans "Classification rules"; the sidebar says "Rules" and "Unclassified".
"""
import re

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user


class PageNameTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("admin@a.test", Role.ADMIN, make_org("Org A"))

    def html(self, url_name):
        self.client.force_login(self.admin)
        response = self.client.get(reverse(url_name))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def heading(self, html):
        return re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S).group(1).strip()

    def test_rules_page_says_rules_everywhere(self):
        html = self.html("rule_list")
        self.assertEqual(self.heading(html), "Rules")
        self.assertIn("<title>Rules", html)
        self.assertNotIn("Classification rules", html)

    def test_unclassified_page_says_unclassified_and_crumb_says_rules(self):
        html = self.html("unclassified_list")
        self.assertEqual(self.heading(html), "Unclassified")
        self.assertIn("<title>Unclassified", html)
        self.assertNotIn("Classification rules", html)
        self.assertNotIn("Unclassified items", html)
        crumb = re.search(r'<a href="%s">(.*?)</a>' % re.escape(reverse("rule_list")), html, re.S)
        self.assertEqual(crumb.group(1), "Rules")
