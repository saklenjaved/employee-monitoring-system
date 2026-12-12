"""UX-8: the exclusions page has a page header and a table with a named header row and a body."""
import re

from django.urls import reverse

from screenshots import services
from screenshots.tests.test_pages import ScreenshotPageTestCase


class ExclusionTableMarkupTests(ScreenshotPageTestCase):
    def html(self):
        self.client.force_login(self.admin_a)
        return self.client.get(reverse("screenshot_exclusions")).content.decode()

    def test_heading_is_in_the_page_header_and_not_in_a_card(self):
        html = self.html()
        self.assertEqual(len(re.findall(r"<h1[ >]", html)), 1)
        self.assertRegex(html, r'<div class="page-header">\s*<div>\s*<h1>Screenshot exclusions</h1>')

    def test_rows_sit_in_a_body_below_a_header_with_no_unnamed_column(self):
        services.add_exclusion(self.admin_a, self.org_a, user=self.e1)
        table = re.search(r'<table class="data-table">(.*?)</table>', self.html(), re.S).group(1)
        head = re.search(r"<thead>(.*?)</thead>", table, re.S).group(1)
        body = re.search(r"<tbody>(.*?)</tbody>", table, re.S).group(1)
        self.assertIn('<span class="sr-only">Actions</span>', head)
        self.assertIn("Erin One", body)
        self.assertNotIn("Erin One", head)

    def test_the_empty_list_still_has_both_parts(self):
        html = self.html()
        self.assertIn("<thead>", html)
        self.assertRegex(html, r"<tbody>\s*<tr><td[^>]*>Nobody is excluded\.")
