"""UX-65 second pass: names on odd states (bad query strings, long or hostile search text, page out of
range), the messages shown after a change, other entry points, and the access edges (signed out,
deactivated organization, Super Admin). Written from the ticket and ui-ux-standard sections 0 and 8."""
import re
from datetime import date, timedelta

from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.models import ItemUsageDaily
from productivity.models import ClassificationRule

BANNED = ("Classification rules", "classification rules", "Unclassified items", "unclassified items")


def text_of(pattern, html):
    match = re.search(pattern, html, re.S)
    assert match, pattern
    return re.sub(r"<[^>]+>", "", match.group(1)).strip()


class SecondPassBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.employee = make_user("e@a.test", Role.EMPLOYEE, cls.org)
        cls.rules_url = reverse("rule_list")
        cls.uc_url = reverse("unclassified_list")

    def page(self, url, **extra):
        self.client.force_login(self.admin)
        response = self.client.get(url, **extra)
        self.assertEqual(response.status_code, 200, url)
        return response.content.decode()

    def assert_names(self, html, h1, title):
        self.assertEqual(text_of(r"<h1[^>]*>(.*?)</h1>", html), h1)
        self.assertTrue(text_of(r"<title>(.*?)</title>", html).startswith(title))
        for phrase in BANNED:
            self.assertNotIn(phrase, html)

    def add_usage(self, count):
        day = date.today() - timedelta(days=1)
        for number in range(count):
            ItemUsageDaily.objects.create(
                organization=self.org, user=self.employee, date=day, item_type="app",
                name="app%03d.exe" % number, seconds=1000 - number,
            )


class OddQueryStrings(SecondPassBase):
    def test_rules_page_out_of_range_keeps_names(self):
        self.assert_names(self.page(self.rules_url + "?page=9999"), "Rules", "Rules")

    def test_unclassified_page_out_of_range_keeps_names(self):
        self.add_usage(3)
        self.assert_names(self.page(self.uc_url + "?page=9999"), "Unclassified", "Unclassified")

    def test_unclassified_page_not_a_number_keeps_names(self):
        self.assert_names(self.page(self.uc_url + "?page=abc&sort=zzz&dir=sideways"), "Unclassified", "Unclassified")

    def test_rules_unknown_filter_values_keep_names(self):
        url = self.rules_url + "?item_type=bogus&category=bogus&applies_to=notanumber&sort=zzz"
        self.assert_names(self.page(url), "Rules", "Rules")

    def test_unclassified_unknown_type_filter_keeps_names(self):
        self.assert_names(self.page(self.uc_url + "?item_type=bogus"), "Unclassified", "Unclassified")

    def test_very_long_search_keeps_names(self):
        long_text = "x" * 5000
        self.assert_names(self.page(self.rules_url + "?q=" + long_text), "Rules", "Rules")
        self.assert_names(self.page(self.uc_url + "?q=" + long_text), "Unclassified", "Unclassified")

    def test_hostile_search_text_is_escaped_and_does_not_add_a_heading(self):
        for url in (self.rules_url, self.uc_url):
            html = self.page(url + "?q=%3Ch1%3EClassification+rules%3C%2Fh1%3E")
            self.assertEqual(len(re.findall(r"<h1[\s>]", html)), 1, url)
            self.assertNotIn("<h1>Classification rules</h1>", html)


class AfterAChange(SecondPassBase):
    def messages_after(self, response):
        return [str(m) for m in get_messages(response.wsgi_request)]

    def test_rule_change_redirect_lands_on_rules_page_with_clean_text(self):
        rule = ClassificationRule.objects.create(
            organization=self.org, item_type="app", pattern="x.exe", category="productive")
        self.client.force_login(self.admin)
        response = self.client.post(reverse("rule_change", args=[rule.pk]), {"category": "neutral"}, follow=True)
        html = response.content.decode()
        self.assertEqual(response.redirect_chain[-1][0], self.rules_url)
        self.assertIn("Rule updated.", html)
        self.assert_names(html, "Rules", "Rules")

    def test_valid_create_redirects_to_rules_and_toast_uses_rule_wording(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            self.rules_url, {"item_type": "app", "pattern": "new.exe", "category": "productive"}, follow=True)
        html = response.content.decode()
        self.assertIn("Rule created.", html)
        self.assert_names(html, "Rules", "Rules")

    def test_duplicate_create_rerender_keeps_names_and_wording(self):
        ClassificationRule.objects.create(
            organization=self.org, item_type="app", pattern="dup.exe", category="productive")
        self.client.force_login(self.admin)
        response = self.client.post(
            self.rules_url, {"item_type": "app", "pattern": "dup.exe", "category": "neutral"})
        html = response.content.decode()
        self.assertEqual(response.status_code, 200)
        self.assert_names(html, "Rules", "Rules")

    def test_classify_from_unclassified_returns_to_unclassified_with_clean_toast(self):
        self.add_usage(1)
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("unclassified_classify"),
            {"item_type": "app", "name": "app000.exe", "category": "productive"}, follow=True)
        html = response.content.decode()
        self.assertEqual(response.redirect_chain[-1][0], self.uc_url)
        self.assertIn("app000.exe classified as productive.", html)
        self.assert_names(html, "Unclassified", "Unclassified")
        self.assertIn("Everything is classified", html)

    def test_failed_classify_toast_has_no_banned_wording(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("unclassified_classify"), {"item_type": "app", "name": "a.exe", "category": "nope"}, follow=True)
        html = response.content.decode()
        self.assertIn("Could not classify that item.", html)
        self.assert_names(html, "Unclassified", "Unclassified")

    def test_htmx_classify_reply_has_no_banned_wording(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("unclassified_classify"), {"item_type": "app", "name": "a.exe", "category": "nope"},
            HTTP_HX_REQUEST="true")
        blob = response.content.decode() + response.get("HX-Trigger", "")
        for phrase in BANNED:
            self.assertNotIn(phrase, blob)


class OtherEntryPoints(SecondPassBase):
    def test_dashboard_link_to_unclassified_exists_and_opens_the_page_named_unclassified(self):
        self.add_usage(1)  # UX-90: the dashboard link is the attention row, shown when items need a category
        links = self.links_to_unclassified("dashboard_organization")
        self.assertTrue(links, "the dashboard has no link to the Unclassified page")
        self.client.force_login(self.admin)
        response = self.client.get(self.uc_url)
        self.assertEqual(text_of(r"<h1[^>]*>(.*?)</h1>", response.content.decode()), "Unclassified")

    def links_to_unclassified(self, url_name):
        html = self.page(reverse(url_name))
        return re.findall(r'<a [^>]*href="%s"[^>]*>(.*?)</a>' % re.escape(self.uc_url), html, re.S)

    def test_every_link_to_unclassified_reads_unclassified_not_unclassified_items(self):
        self.add_usage(1)  # UX-90: the dashboard link is the attention row, shown when items need a category
        for name in ("dashboard_organization", "rule_list", "unclassified_list"):
            links = self.links_to_unclassified(name)
            if name != "unclassified_list":  # the page itself may have no link to itself
                self.assertTrue(links, "%s has no link to the Unclassified page" % name)
            for text in links:
                self.assertNotIn("Unclassified items", text, name)

    def test_sidebar_marks_rules_current_on_both_pages_and_tabs_mark_the_exact_page(self):
        # UX-90: Unclassified has no sidebar item. The sidebar keeps Rules current on both pages,
        # and the two tabs say which of the two pages is open.
        rules_html = self.page(self.rules_url)
        uc_html = self.page(self.uc_url)
        sidebar = r'<a href="%s"[^>]*aria-current="page"[^>]*title="Rules"'
        self.assertRegex(rules_html, sidebar % re.escape(self.rules_url))
        self.assertRegex(uc_html, sidebar % re.escape(self.rules_url))
        self.assertNotIn('title="Unclassified"', uc_html)
        tab = r'<a href="%s" aria-current="page">%s</a>'
        self.assertRegex(rules_html, tab % (re.escape(self.rules_url), "Rules"))
        self.assertNotRegex(rules_html, tab % (re.escape(self.uc_url), "Unclassified"))
        self.assertRegex(uc_html, tab % (re.escape(self.uc_url), "Unclassified"))
        self.assertNotRegex(uc_html, tab % (re.escape(self.rules_url), "Rules"))

    def test_sidebar_rules_entry_marked_current_after_invalid_post(self):
        self.client.force_login(self.admin)
        html = self.client.post(self.rules_url, {"item_type": "app", "pattern": "", "category": "x"}).content.decode()
        self.assertRegex(html, r'<a href="%s"[^>]*aria-current="page"' % re.escape(self.rules_url))

    def test_htmx_partial_of_unclassified_has_no_second_title_or_heading_outside_list(self):
        self.add_usage(1)
        self.client.force_login(self.admin)
        html = self.client.get(self.uc_url, HTTP_HX_REQUEST="true").content.decode()
        self.assertNotIn("Unclassified items", html)
        self.assertNotIn("Classification rules", html)


class AccessEdges(SecondPassBase):
    def test_signed_out_is_sent_to_sign_in_and_page_names_do_not_leak(self):
        for url in (self.rules_url, self.uc_url):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            if response.status_code == 302:
                self.assertEqual(response["Location"].split("?")[0], reverse("login"), url)
            self.assertNotIn("New rule", response.content.decode())

    def test_deactivated_organization_admin_cannot_see_either_page(self):
        self.org.is_active = False
        self.org.save()
        self.client.force_login(self.admin)
        for url in (self.rules_url, self.uc_url):
            first = self.client.get(url)
            self.assertEqual(first.status_code, 302, url)
            self.assertEqual(first["Location"].split("?")[0], reverse("login"), url)
            html = self.client.get(url, follow=True).content.decode()
            self.assertNotIn("Everything is classified", html, url)
            self.assertNotIn("New rule", html, url)

    def test_super_admin_denial_does_not_render_the_rules_page_heading(self):
        self.client.force_login(make_super_admin())
        for url in (self.rules_url, self.uc_url):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 403)
            self.assertNotEqual(text_of(r"<h1[^>]*>(.*?)</h1>", response.content.decode()), "Rules")
            self.assertNotEqual(text_of(r"<h1[^>]*>(.*?)</h1>", response.content.decode()), "Unclassified")

    def test_other_org_rules_and_usage_never_appear_on_pages(self):
        other = make_org("Org B")
        other_user = make_user("e@b.test", Role.EMPLOYEE, other)
        ClassificationRule.objects.create(organization=other, item_type="app", pattern="secretb.exe", category="neutral")
        ItemUsageDaily.objects.create(
            organization=other, user=other_user, date=date.today() - timedelta(days=1),
            item_type="app", name="usageb.exe", seconds=500)
        self.assertNotIn("secretb.exe", self.page(self.rules_url))
        self.assertNotIn("usageb.exe", self.page(self.uc_url))

    def test_wrong_method_on_classify_does_not_render_a_page_with_banned_names(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("unclassified_classify"))
        self.assertEqual(response.status_code, 405)
