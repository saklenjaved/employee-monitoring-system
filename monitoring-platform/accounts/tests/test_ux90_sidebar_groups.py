"""UX-90: the Admin sidebar is grouped by job. Written from the ticket, not from the template."""
import re

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user


def sidebar_groups(html):
    """Return {group name: [link titles]} for the sidebar of the page."""
    nav = re.search(r'<nav class="sidebar-nav".*?</nav>', html, re.S).group(0)
    groups = {}
    for name, body in re.findall(r"<summary><span>(.*?)</span></summary>(.*?)</details>", nav, re.S):
        groups[name] = re.findall(r'<a href="[^"]*"[^>]*title="([^"]+)"', body)
    return groups


class AdminSidebarGroups(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org UX90")
        cls.admin = make_user("admin@ux90.test", Role.ADMIN, cls.org)

    def groups(self):
        self.client.force_login(self.admin)
        return sidebar_groups(self.client.get(reverse("dashboard"), follow=True).content.decode())

    def test_monitoring_and_screenshot_settings_sit_together_in_one_settings_group(self):
        groups = self.groups()
        self.assertIn("Monitoring settings", groups["Settings"])
        self.assertIn("Screenshot settings", groups["Settings"])

    def test_no_group_is_called_setup_or_compliance(self):
        groups = self.groups()
        self.assertNotIn("Setup", groups)
        self.assertNotIn("Compliance", groups)

    def test_no_group_has_a_single_item(self):
        for name, links in self.groups().items():
            if name != "Overview":  # Overview holds the dashboard only on purpose
                self.assertGreater(len(links), 1, name)

    def test_unclassified_is_not_a_sidebar_item_and_every_item_appears_once(self):
        groups = self.groups()
        everything = [title for links in groups.values() for title in links]
        self.assertNotIn("Unclassified", everything)
        self.assertEqual(len(everything), len(set(everything)))

    def test_audit_logs_sit_next_to_screenshots(self):
        groups = self.groups()
        self.assertIn("Screenshots", groups["Monitoring"])
        self.assertIn("Audit logs", groups["Monitoring"])

    def test_deployment_is_still_reachable(self):
        everything = [title for links in self.groups().values() for title in links]
        self.assertIn("Deployment", everything)

    def test_screenshot_settings_stays_current_on_the_exclusions_page(self):
        self.client.force_login(self.admin)
        html = self.client.get(reverse("screenshot_exclusions"), follow=True).content.decode()
        self.assertRegex(html, r'aria-current="page"[^>]*title="Screenshot settings"')


class RulesPageReachesUnclassified(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org UX90 tabs")
        cls.admin = make_user("admin@ux90tabs.test", Role.ADMIN, cls.org)

    def test_rules_page_has_a_link_to_unclassified_and_back(self):
        self.client.force_login(self.admin)
        rules = self.client.get(reverse("rule_list")).content.decode()
        unclassified = self.client.get(reverse("unclassified_list")).content.decode()
        self.assertIn('<nav class="sub-nav"', rules)
        self.assertIn('href="%s"' % reverse("unclassified_list"), rules)
        self.assertIn('href="%s"' % reverse("rule_list"), unclassified)

    def test_tabs_come_after_the_page_heading_in_reading_order(self):
        # UX-308: a screen reader must reach the h1 before the tabs.
        self.client.force_login(self.admin)
        for name in ("rule_list", "unclassified_list"):
            html = self.client.get(reverse(name)).content.decode()
            self.assertLess(html.index("<h1"), html.index('<nav class="sub-nav"'), name)

    def test_phone_size_rule_for_tabs_is_in_the_one_phone_block_and_beats_the_base_rule(self):
        # The 44 px phone rule must win over the 36 px base rule at 375 px, and UX-68 allows only one phone block.
        # It wins by the element name (nav.sub-nav a is stronger than .sub-nav a), not by coming later.
        self.client.force_login(self.admin)
        html = self.client.get(reverse("rule_list")).content.decode()
        self.assertEqual(html.count("@media (max-width: 640px)"), 1)
        phone_block_start = html.index("@media (max-width: 640px)")
        phone_rule = html.index("nav.sub-nav a { min-height: 44px; }")
        base_rule = html.index(".sub-nav a { display")
        self.assertGreater(phone_rule, phone_block_start)
        self.assertNotEqual(phone_rule, base_rule)
        self.assertIn("min-height: 36px", html[base_rule : base_rule + 200])

    def test_the_tabs_do_not_show_for_other_roles(self):
        # Other roles get 403 and the tabs never reach them.
        for user in (make_user("m@ux90tabs.test", Role.MANAGER, self.org),
                     make_user("e@ux90tabs.test", Role.EMPLOYEE, self.org), make_super_admin()):
            self.client.force_login(user)
            for name in ("rule_list", "unclassified_list"):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 403, (user.role, name))
                self.assertNotIn('<nav class="sub-nav"', response.content.decode())


class OtherRolesKeepTheirSidebar(TestCase):
    def test_super_admin_and_manager_sidebars_are_unchanged(self):
        org = make_org("Org UX90 roles")
        manager = make_user("m@ux90roles.test", Role.MANAGER, org)
        self.client.force_login(manager)
        groups = sidebar_groups(self.client.get(reverse("dashboard"), follow=True).content.decode())
        self.assertEqual(groups["Monitoring"], ["Screenshots"])
        self.assertNotIn("Settings", groups)
        self.client.force_login(make_super_admin())
        groups = sidebar_groups(self.client.get(reverse("dashboard"), follow=True).content.decode())
        self.assertEqual(groups["Administration"], ["Organizations", "Admins", "Audit logs"])
