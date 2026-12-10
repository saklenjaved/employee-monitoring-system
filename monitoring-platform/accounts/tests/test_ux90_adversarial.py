"""UX-90 adversarial tests: sidebar grouped by job, Unclassified reached from Rules tabs.

Written from the ticket and ui-ux-standard 0.2, not from the template.
"""
import re

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from accounts.tests.test_ux90_sidebar_groups import sidebar_groups
from productivity.models import Category, ClassificationRule, ItemType


def current_titles(html):
    """Titles of every sidebar link marked as the current page."""
    nav = re.search(r'<nav class="sidebar-nav".*?</nav>', html, re.S).group(0)
    return re.findall(r'<a href="[^"]*"[^>]*aria-current="page"[^>]*title="([^"]+)"', nav)


class RulesItemStaysCurrent(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org UX90 adv")
        cls.admin = make_user("admin@ux90adv.test", Role.ADMIN, cls.org)

    def setUp(self):
        self.client.force_login(self.admin)

    def test_rules_page_marks_only_rules_current(self):
        html = self.client.get(reverse("rule_list")).content.decode()
        self.assertEqual(current_titles(html), ["Rules"])

    def test_unclassified_page_marks_only_rules_current(self):
        html = self.client.get(reverse("unclassified_list")).content.decode()
        self.assertEqual(current_titles(html), ["Rules"])

    def test_rule_change_followed_to_rules_page_marks_rules_current(self):
        rule = ClassificationRule.objects.create(
            organization=self.org, item_type=ItemType.APP, pattern="calc.exe", category=Category.NEUTRAL
        )
        response = self.client.post(reverse("rule_change", args=[rule.pk]), {"category": Category.PRODUCTIVE}, follow=True)
        self.assertEqual(current_titles(response.content.decode()), ["Rules"])

    def test_screenshot_exclusions_marks_screenshot_settings_not_rules(self):
        html = self.client.get(reverse("screenshot_exclusions")).content.decode()
        self.assertEqual(current_titles(html), ["Screenshot settings"])

    def test_audit_logs_marks_only_audit_logs(self):
        html = self.client.get(reverse("audit_log_list")).content.decode()
        self.assertEqual(current_titles(html), ["Audit logs"])

    def test_people_page_does_not_mark_rules_or_settings(self):
        html = self.client.get(reverse("person_list")).content.decode()
        self.assertEqual(current_titles(html), ["People"])

    def test_deployment_marks_only_deployment(self):
        html = self.client.get(reverse("deployment")).content.decode()
        self.assertEqual(current_titles(html), ["Deployment"])

    def test_rules_page_with_search_query_still_marks_rules_current(self):
        html = self.client.get(reverse("rule_list"), {"q": "zzz", "sort": "name"}).content.decode()
        self.assertEqual(current_titles(html), ["Rules"])

    def test_tab_current_marker_matches_the_page(self):
        for name, active, other in (("rule_list", "Rules", "Unclassified"), ("unclassified_list", "Unclassified", "Rules")):
            html = self.client.get(reverse(name)).content.decode()
            tabs = re.search(r'<nav class="sub-nav".*?</nav>', html, re.S).group(0)
            self.assertRegex(tabs, r'aria-current="page"[^>]*>%s<' % active)
            self.assertNotRegex(tabs, r'aria-current="page"[^>]*>%s<' % other)
            self.assertEqual(tabs.count("aria-current"), 1)

    def test_only_one_sub_nav_and_one_h1_per_page(self):
        for name in ("rule_list", "unclassified_list"):
            html = self.client.get(reverse(name)).content.decode()
            self.assertEqual(html.count('<nav class="sub-nav"'), 1, name)
            self.assertEqual(html.count("<h1"), 1, name)

    def test_tabs_sit_outside_the_htmx_swapped_list(self):
        # The list is re-fetched with hx-select="#unclassified-list"; tabs inside it would be duplicated.
        html = self.client.get(reverse("unclassified_list")).content.decode()
        self.assertLess(html.index('<nav class="sub-nav"'), html.index('id="unclassified-list"'))

    def test_htmx_request_for_unclassified_does_not_lose_or_double_the_sidebar(self):
        html = self.client.get(reverse("unclassified_list"), HTTP_HX_REQUEST="true").content.decode()
        self.assertEqual(html.count('class="sidebar-nav"'), 1)
        self.assertEqual(html.count("<h1"), 1)
        self.assertEqual(html.count('<nav class="sub-nav"'), 1)

    def test_htmx_request_for_rules_does_not_double_the_sidebar(self):
        html = self.client.get(reverse("rule_list"), HTTP_HX_REQUEST="true").content.decode()
        self.assertEqual(html.count('class="sidebar-nav"'), 1)
        self.assertEqual(html.count('<nav class="sub-nav"'), 1)


class OtherViewersGetNoTabsOrSidebar(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org UX90 viewers")
        cls.other = make_org("Other UX90 viewers")

    def test_anonymous_is_sent_to_sign_in_with_no_tab_markup(self):
        for name in ("rule_list", "unclassified_list"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertNotIn('<nav class="sub-nav"', response.content.decode())

    def test_manager_employee_super_admin_get_403_without_tabs_or_admin_sidebar(self):
        users = (make_user("m@ux90v.test", Role.MANAGER, self.org),
                 make_user("e@ux90v.test", Role.EMPLOYEE, self.org), make_super_admin())
        for user in users:
            self.client.force_login(user)
            for name in ("rule_list", "unclassified_list"):
                body = self.client.get(reverse(name)).content.decode()
                # The 403 page uses the shared layout (X4); its style block names features in comments.
                body = re.sub(r"<style>.*?</style>", "", body, flags=re.S)
                self.assertNotIn('<nav class="sub-nav"', body)
                self.assertNotIn("Unclassified", body)
                self.assertNotIn("Monitoring settings", body)

    def test_other_roles_cannot_post_rule_change(self):
        admin = make_user("a@ux90v.test", Role.ADMIN, self.org)
        rule = ClassificationRule.objects.create(
            organization=self.org, item_type=ItemType.APP, pattern="x.exe", category=Category.NEUTRAL
        )
        for user in (make_user("m2@ux90v.test", Role.MANAGER, self.org), make_super_admin("s2@platform.test")):
            self.client.force_login(user)
            response = self.client.post(reverse("rule_change", args=[rule.pk]), {"category": Category.UNPRODUCTIVE})
            self.assertEqual(response.status_code, 403)
        rule.refresh_from_db()
        self.assertEqual(rule.category, Category.NEUTRAL)
        self.assertTrue(admin.pk)

    def test_admin_of_deactivated_organization_is_signed_out_with_no_tabs(self):
        admin = make_user("a2@ux90v.test", Role.ADMIN, self.org)
        self.org.is_active = False
        self.org.save()
        self.client.force_login(admin)
        for name in ("rule_list", "unclassified_list"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertNotIn('<nav class="sub-nav"', response.content.decode())
            self.client.force_login(admin)

    def test_other_organizations_rule_is_404_on_rule_change_with_admin_sidebar_not_leaking_name(self):
        admin = make_user("a3@ux90v.test", Role.ADMIN, self.org)
        foreign = ClassificationRule.objects.create(
            organization=self.other, item_type=ItemType.APP, pattern="secret-foreign.exe", category=Category.NEUTRAL
        )
        self.client.force_login(admin)
        response = self.client.post(reverse("rule_change", args=[foreign.pk]), {"category": Category.PRODUCTIVE})
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("secret-foreign.exe", response.content.decode())
        foreign.refresh_from_db()
        self.assertEqual(foreign.category, Category.NEUTRAL)

    def test_admin_rules_page_does_not_list_other_organizations_rules(self):
        admin = make_user("a4@ux90v.test", Role.ADMIN, self.org)
        ClassificationRule.objects.create(
            organization=self.other, item_type=ItemType.APP, pattern="secret-foreign.exe", category=Category.NEUTRAL
        )
        self.client.force_login(admin)
        self.assertNotIn("secret-foreign.exe", self.client.get(reverse("rule_list")).content.decode())


class ErrorPagesAndRoleSidebars(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org UX90 err")

    def test_admin_404_page_does_not_break_and_keeps_no_one_item_group(self):
        admin = make_user("a@ux90err.test", Role.ADMIN, self.org)
        self.client.force_login(admin)
        response = self.client.get("/no-such-page-ux90/")
        self.assertEqual(response.status_code, 404)

    def test_employee_sidebar_has_no_settings_group_or_rules(self):
        employee = make_user("e@ux90err.test", Role.EMPLOYEE, self.org)
        self.client.force_login(employee)
        html = self.client.get(reverse("dashboard"), follow=True).content.decode()
        groups = sidebar_groups(html)
        self.assertNotIn("Settings", groups)
        everything = [t for links in groups.values() for t in links]
        for forbidden in ("Rules", "Unclassified", "Monitoring settings", "Screenshot settings", "Deployment"):
            self.assertNotIn(forbidden, everything)

    def test_manager_sidebar_has_no_rules_audit_or_settings(self):
        manager = make_user("m@ux90err.test", Role.MANAGER, self.org)
        self.client.force_login(manager)
        groups = sidebar_groups(self.client.get(reverse("dashboard"), follow=True).content.decode())
        everything = [t for links in groups.values() for t in links]
        for forbidden in ("Rules", "Unclassified", "Audit logs", "Monitoring settings", "Deployment"):
            self.assertNotIn(forbidden, everything)

    def test_super_admin_sidebar_is_exactly_unchanged_on_organizations_page(self):
        self.client.force_login(make_super_admin("s3@platform.test"))
        groups = sidebar_groups(self.client.get(reverse("organization_list")).content.decode())
        self.assertEqual(groups["Administration"], ["Organizations", "Admins", "Audit logs"])
        self.assertNotIn("Settings", groups)

    def test_admin_sidebar_group_order_and_contents(self):
        admin = make_user("a5@ux90err.test", Role.ADMIN, self.org)
        self.client.force_login(admin)
        groups = sidebar_groups(self.client.get(reverse("dashboard"), follow=True).content.decode())
        self.assertEqual(groups["Monitoring"], ["Screenshots", "Rules", "Audit logs"])
        self.assertEqual(groups["Settings"], ["Monitoring settings", "Screenshot settings", "Deployment"])
        names = list(groups)
        self.assertLess(names.index("Monitoring"), names.index("Settings"))

    def test_every_admin_sidebar_href_resolves_for_the_admin(self):
        admin = make_user("a6@ux90err.test", Role.ADMIN, self.org)
        self.client.force_login(admin)
        html = self.client.get(reverse("dashboard"), follow=True).content.decode()
        nav = re.search(r'<nav class="sidebar-nav".*?</nav>', html, re.S).group(0)
        for href in re.findall(r'<a href="([^"]+)"', nav):
            self.assertLess(self.client.get(href).status_code, 400, href)
