"""UX-252: a jump to #employees on the Deployment page lands clear of the sticky top bar.

Hand-worked from ui-ux-standard section 6. The top bar is 60 px high, so the margin must be more than 60 px.
The dashboard links to #employees (the "Show online PCs" tile), so the id must exist exactly once.
"""
import re

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user

TOP_BAR_PX = 60


class EmployeesJumpTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("admin@jump.test", Role.ADMIN, make_org("Jump Org"))

    def page(self):
        self.client.force_login(self.admin)
        html = self.client.get(reverse("deployment"), secure=True).content.decode()
        return re.sub(r"/\*.*?\*/", "", html, flags=re.DOTALL)  # comments may mention the word

    def test_the_jump_target_exists_once(self):
        self.assertEqual(self.page().count('id="employees"'), 1)

    def test_the_target_clears_the_sticky_bar_by_more_than_its_height(self):
        html = self.page()
        tag = re.search(r'<(\w+)[^>]*\bid="employees"', html).group(1)
        rule = re.search(r"\.content \[id\]:is\(([^)]*)\) \{([^}]*)\}", html)
        self.assertIsNotNone(rule, "no shared rule for jump-target sections")
        self.assertIn(tag, [name.strip() for name in rule.group(1).split(",")])
        margin = re.search(r"scroll-margin-top:\s*(\d+)px", rule.group(2))
        self.assertIsNotNone(margin)
        self.assertGreater(int(margin.group(1)), TOP_BAR_PX)

    def test_no_page_wide_scroll_padding_is_added(self):
        # UX-150 found that a page-wide padding made the page jump when focus entered the top bar.
        self.assertNotIn("scroll-padding", self.page())
