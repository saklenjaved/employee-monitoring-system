"""UX-152: a focused control in the page stays clear of the sticky top bar.

Hand-worked from ui-ux-standard section 6 (focus not hidden, WCAG 2.2 2.4.11).
The top bar is 60 px high, so the margin must be more than 60 px.
A page-wide scroll-padding is forbidden: UX-150 found it made the page jump when focus entered the top bar.
"""
import re

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user

TOP_BAR_PX = 60
CONTROLS = ["a", "button", "input", "select", "textarea", "summary", "[tabindex]"]


class FocusClearOfTopBarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("admin@focus.test", Role.ADMIN, make_org("Focus Org"))

    def page(self):
        self.client.force_login(self.admin)
        html = self.client.get(reverse("deployment"), secure=True).content.decode()
        return re.sub(r"/\*.*?\*/", "", html, flags=re.DOTALL)  # comments may mention the word

    def rule(self):
        match = re.search(r"\.content :is\(([^)]*)\) \{([^}]*)\}", self.page())
        self.assertIsNotNone(match, "no scroll-margin rule for controls inside .content")
        return match

    def test_every_kind_of_focusable_control_is_covered(self):
        listed = [name.strip() for name in self.rule().group(1).split(",")]
        for control in CONTROLS:
            self.assertIn(control, listed)

    def test_the_margin_is_more_than_the_top_bar_height(self):
        margin = re.search(r"scroll-margin-top:\s*(\d+)px", self.rule().group(2))
        self.assertIsNotNone(margin)
        self.assertGreater(int(margin.group(1)), TOP_BAR_PX)

    def test_the_rule_is_inside_content_so_the_top_bar_and_sidebar_are_untouched(self):
        self.assertTrue(self.rule().group(0).startswith(".content "))
        self.assertNotIn("scroll-padding", self.page())
