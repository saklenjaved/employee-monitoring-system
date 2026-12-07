"""UX-103 follow-up: the closed "Needs attention" list must not draw over the cards below it.

A closed <details> must hide everything except its summary. The list used to render outside the box and
cover the page, so the "Show employees" link could not be clicked. These tests check the page ships the rule
that hides the closed content, for both the list and the "All clear" message.
"""
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user

CLOSED_RULE = ".attn-details:not([open]) > :not(summary) { display: none; }"


class AttentionListCollapsedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)

    def test_the_admin_dashboard_hides_the_closed_list_with_a_rule(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertContains(response, CLOSED_RULE)

    def test_the_rule_is_inside_a_style_block_not_in_a_comment_or_text(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse("dashboard_organization")).content.decode()
        rule_at = page.index(CLOSED_RULE)
        style_open = page.rfind("<style", 0, rule_at)
        style_closed_before = page.rfind("</style>", 0, rule_at)
        self.assertGreater(style_open, style_closed_before)

    def test_other_roles_cannot_open_the_admin_dashboard(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotContains(response, CLOSED_RULE, status_code=response.status_code)
