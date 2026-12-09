"""UX-65 attacks: leftover banned wording ("Classification rules", "Unclassified items") on every state of
the Rules and Unclassified pages, other roles, the HTMX refresh and the sidebar. Written from the ticket
and ui-ux-standard section 0 (one name per place) and section 8 (glossary)."""
import re
from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.models import ItemUsageDaily
from productivity.models import ClassificationRule

BANNED = ("Classification rules", "classification rules", "Unclassified items", "unclassified items")


def first(pattern, html):
    match = re.search(pattern, html, re.S)
    assert match, pattern
    return re.sub(r"<[^>]+>", "", match.group(1)).strip()


class PageNameAttacks(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.employee = make_user("e@a.test", Role.EMPLOYEE, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.rules_url = reverse("rule_list")
        cls.uc_url = reverse("unclassified_list")

    def get(self, url, user=None, **extra):
        self.client.force_login(user or self.admin)
        return self.client.get(url, **extra)

    def assert_no_banned(self, html):
        for phrase in BANNED:
            self.assertNotIn(phrase, html)

    def add_usage(self, count):
        day = date.today() - timedelta(days=1)
        for number in range(count):
            ItemUsageDaily.objects.create(
                organization=self.org, user=self.employee, date=day, item_type="app",
                name="app%03d.exe" % number, seconds=1000 - number,
            )

    # --- Rules page states
    def test_rules_empty_state_has_no_banned_wording_and_right_names(self):
        html = self.get(self.rules_url).content.decode()
        self.assertIn("No rules yet", html)
        self.assert_no_banned(html)
        self.assertEqual(first(r"<h1[^>]*>(.*?)</h1>", html), "Rules")
        self.assertEqual(first(r"<title>(.*?)</title>", html).split(" ")[0], "Rules")

    def test_rules_filtered_empty_view_has_no_banned_wording(self):
        html = self.get(self.rules_url + "?q=zzznomatch").content.decode()
        self.assertIn("No rules match", html)
        self.assert_no_banned(html)

    def test_rules_page_with_rows_has_no_banned_wording(self):
        ClassificationRule.objects.create(organization=self.org, item_type="app", pattern="x.exe", category="productive")
        html = self.get(self.rules_url).content.decode()
        self.assertIn("x.exe", html)
        self.assert_no_banned(html)

    def test_rules_invalid_post_rerender_keeps_names(self):
        self.client.force_login(self.admin)
        html = self.client.post(self.rules_url, {"item_type": "app", "pattern": "", "category": "productive"}).content.decode()
        self.assertEqual(first(r"<h1[^>]*>(.*?)</h1>", html), "Rules")
        self.assert_no_banned(html)

    def test_rules_breadcrumb_ends_in_rules_and_starts_at_dashboard(self):
        html = self.get(self.rules_url).content.decode()
        crumbs = re.search(r'<[^>]*class="crumbs"[^>]*>(.*?)</(?:nav|div|p|ol)>', html, re.S)
        self.assertIsNotNone(crumbs)
        text = re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", crumbs.group(1)))
        self.assertTrue(text.endswith("Dashboard/Rules"), text)

    def test_rules_link_to_unclassified_uses_sidebar_name(self):
        html = self.get(self.rules_url).content.decode()
        link = re.findall(r'<a href="%s"[^>]*>(.*?)</a>' % re.escape(self.uc_url), html, re.S)
        self.assertTrue(link)
        for text in link:
            self.assertEqual(re.sub(r"<[^>]+>", "", text).strip(), "Unclassified")

    # --- Unclassified page states
    def test_unclassified_empty_state_names(self):
        html = self.get(self.uc_url).content.decode()
        self.assertIn("Everything is classified", html)
        self.assert_no_banned(html)
        self.assertEqual(first(r"<h1[^>]*>(.*?)</h1>", html), "Unclassified")

    def test_unclassified_filtered_empty_view_names(self):
        self.add_usage(1)
        html = self.get(self.uc_url + "?q=zzznomatch").content.decode()
        self.assertIn("No items match", html)
        self.assert_no_banned(html)

    def test_unclassified_second_page_keeps_names(self):
        self.add_usage(60)
        html = self.get(self.uc_url + "?page=2").content.decode()
        self.assertIn("app", html)
        self.assertEqual(first(r"<h1[^>]*>(.*?)</h1>", html), "Unclassified")
        self.assertEqual(first(r"<title>(.*?)</title>", html).split(" ")[0], "Unclassified")
        self.assert_no_banned(html)

    def test_unclassified_htmx_refresh_has_no_banned_wording(self):
        self.add_usage(2)
        response = self.get(self.uc_url + "?q=app", HTTP_HX_REQUEST="true")
        self.assertEqual(response.status_code, 200)
        self.assert_no_banned(response.content.decode())
        self.assertIn('id="unclassified-list"', response.content.decode())

    def test_unclassified_breadcrumb_is_rules_then_unclassified(self):
        html = self.get(self.uc_url).content.decode()
        crumbs = re.search(r'<[^>]*class="crumbs"[^>]*>(.*?)</(?:nav|div|p|ol)>', html, re.S)
        self.assertIsNotNone(crumbs)
        text = re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", crumbs.group(1)))
        self.assertTrue(text.endswith("Rules/Unclassified"), text)
        self.assertIn('href="%s"' % self.rules_url, crumbs.group(1))

    def test_unclassified_only_one_h1(self):
        html = self.get(self.uc_url).content.decode()
        self.assertEqual(len(re.findall(r"<h1[\s>]", html)), 1)

    def test_rules_only_one_h1(self):
        html = self.get(self.rules_url).content.decode()
        self.assertEqual(len(re.findall(r"<h1[\s>]", html)), 1)

    # --- Sidebar and aria-labels
    def test_sidebar_labels_match_page_titles_for_admin(self):
        html = self.get(self.rules_url).content.decode()
        self.assertRegex(html, r'<span class="nav-label">Rules</span>')
        # UX-90: Unclassified is not a sidebar item. It is reached from the Rules page.
        self.assertNotRegex(html, r'<span class="nav-label">Unclassified</span>')
        self.assertNotIn('title="Classification rules"', html)

    def test_aria_labels_have_no_banned_wording(self):
        for url in (self.rules_url, self.uc_url):
            html = self.get(url).content.decode()
            for label in re.findall(r'aria-label(?:ledby)?="([^"]*)"', html):
                self.assert_no_banned(label)

    # --- Other roles: no access, and the denial page leaks no page content
    def test_other_roles_are_denied_both_pages(self):
        for user in (self.employee, self.manager, make_super_admin()):
            for url in (self.rules_url, self.uc_url):
                response = self.get(url, user)
                self.assertEqual(response.status_code, 403, (user.role, url))
                self.assertNotIn("Everything is classified", response.content.decode())
                self.assertNotIn("New rule", response.content.decode())

    def test_other_roles_sidebar_has_no_rules_or_unclassified_entries(self):
        for user in (self.employee, self.manager):
            self.client.force_login(user)
            response = self.client.get(reverse("dashboard"))
            html = response.content.decode()
            self.assertNotIn('<span class="nav-label">Unclassified</span>', html)
            self.assertNotIn('<span class="nav-label">Rules</span>', html)
            self.assert_no_banned(html)
