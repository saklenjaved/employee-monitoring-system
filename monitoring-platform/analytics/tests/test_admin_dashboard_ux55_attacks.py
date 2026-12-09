"""UX-55 attacks: the Admin dashboard keeps one home per object.

Intent (docs/todo.md UX-55, ui-ux-standard §0):
- Removed from the Admin dashboard: "Install WinAgent", "Open Employees" (Employees card header only),
  "Manage devices", "Manage teams", "Change monitoring", "Change screenshots", "Open Screenshots (n)",
  "View all activity". Each repeats a sidebar item.
- Kept: "Add employee" (the one primary action), "Export CSV", "View an employee's monitoring",
  and the not-signed-in link in the Needs attention list (owner decision; "Show people" since UX-59).
- Role and tenant scope do not change. Admin sees only its own organization. Manager and Employee stay out.
- The removed pages still have their one home in the sidebar and still open for the roles that may use them.
"""
import re

from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_user
from analytics.tests.test_dashboards import DashboardTestCase
from audit.models import AuditLog

REMOVED_LABEL_PATTERNS = [
    r"install\s+winagent",
    r"open\s+employees",
    r"manage\s+devices",
    r"manage\s+teams",
    r"change\s+monitoring",
    r"change\s+screenshots",
    r"open\s+screenshots",
    r"view\s+all\s+activity",
]

# Pages the removed buttons pointed to. Their one home is the sidebar.
SIDEBAR_HOMES = ["deployment", "person_list", "team_list", "screenshot_list", "audit_log_list"]


def strip_attention_list(html):
    """The Needs attention list keeps its own links (owner decision, ui-ux-standard §0.1)."""
    return re.sub(r'<ul class="attn-list">.*?</ul>', "", html, flags=re.DOTALL)


def strip_sidebar(html):
    """The sidebar (base.html) always links to every page. Only the dashboard body is checked for repeats."""
    return re.sub(r'<aside class="sidebar".*?</aside>', "", html, flags=re.DOTALL)


def dashboard_body(html):
    return strip_sidebar(strip_attention_list(html))


def href_of(html, label_regex):
    """Return the href of the first anchor whose text matches label_regex, or None."""
    match = re.search(r'<a[^>]*href="([^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*' + label_regex, html, flags=re.IGNORECASE)
    return match.group(1).replace("&amp;", "&") if match else None


class Ux55AttackBase(DashboardTestCase):
    def page_html(self, user=None):
        return self.get(user or self.admin_a, "dashboard_organization").content.decode()


class RemovedButtonsAreGoneTests(Ux55AttackBase):
    def test_no_removed_label_appears_in_any_case_or_markup_outside_attention_list(self):
        outside = dashboard_body(self.page_html())
        for pattern in REMOVED_LABEL_PATTERNS:
            self.assertIsNone(re.search(pattern, outside, flags=re.IGNORECASE), pattern)

    def test_open_screenshots_with_count_is_gone(self):
        # The old button read "Open Screenshots (n)". A count in brackets must not bring it back.
        outside = dashboard_body(self.page_html())
        self.assertIsNone(re.search(r"Open\s+Screenshots\s*\(", outside))

    def test_no_form_posts_to_the_install_or_token_pages_outside_attention_list(self):
        # "Install WinAgent" could have been rebuilt as a form button instead of a link.
        outside = dashboard_body(self.page_html())
        for name in ("install_package", "deployment_token_new", "deployment_installer", "deployment_script"):
            self.assertNotIn('action="%s"' % reverse(name), outside)
            self.assertNotIn('href="%s"' % reverse(name), outside)

    def test_no_outside_link_points_at_a_sidebar_home_that_was_removed(self):
        # The removed buttons pointed at these. Nothing outside the attention list may still do so.
        outside = dashboard_body(self.page_html())
        for name in ("deployment", "person_list", "team_list", "screenshot_list", "audit_log_list"):
            self.assertNotIn('href="%s"' % reverse(name), outside, name)


class KeptActionsTests(Ux55AttackBase):
    def test_add_employee_is_still_the_primary_link_to_person_create(self):
        html = self.page_html()
        self.assertEqual(href_of(html, r"Add\s+person"), reverse("person_create"))

    def test_add_employee_link_carries_no_query_string_from_the_page(self):
        # The organization is decided by the server. The link must not carry an organization_id.
        href = href_of(self.page_html(), r"Add\s+person")
        self.assertNotIn("?", href)
        self.assertNotIn("organization", href)

    def test_add_employee_target_opens_for_the_admin_of_that_organization(self):
        href = href_of(self.page_html(), r"Add\s+person")
        self.client.force_login(self.admin_a)
        self.assertEqual(self.client.get(href).status_code, 200)

    def test_export_csv_link_downloads_only_own_organization(self):
        html = self.page_html()
        href = href_of(html, r"Export\s+CSV")
        self.assertIsNotNone(href)
        self.client.force_login(self.admin_a)
        body = self.client.get(href).content.decode()
        # Positive part: the export really contains this organization's people, so an empty file cannot pass.
        self.assertIn("Erin One", body)
        self.assertIn("Eli Two", body)
        self.assertNotIn("Bea Secret", body)
        self.assertNotIn("e@b.test", body)

    def test_export_csv_ignores_an_organization_id_sent_by_the_client(self):
        # Attack: admin of org A asks for org B through a query parameter.
        href = href_of(self.page_html(), r"Export\s+CSV")
        self.client.force_login(self.admin_a)
        body = self.client.get(href, {"organization_id": self.org_b.pk, "org": self.org_b.pk}).content.decode()
        self.assertIn("Erin One", body)
        self.assertNotIn("Bea Secret", body)
        self.assertNotIn("e@b.test", body)

    def test_export_csv_click_writes_exactly_one_audit_entry(self):
        href = href_of(self.page_html(), r"Export\s+CSV")
        self.client.force_login(self.admin_a)
        before = AuditLog.objects.count()
        self.client.get(href)
        self.assertEqual(AuditLog.objects.count(), before + 1)

    def test_view_an_employees_monitoring_link_is_gone_with_the_index(self):
        # UX-88: the employee index and its link were removed. Monitoring is reached from People.
        self.assertNotIn("monitoring</a>", self.page_html().replace("Employees' monitoring", ""))

    def test_needs_attention_not_signed_in_link_is_kept_and_opens_for_admin(self):
        # Owner decision: this one stays. It must still work and show only this organization.
        # UX-59 renamed it, UX-260 named the set ("Show people not signed in"), and filtered the list it opens.
        attention = re.search(r'<ul class="attn-list">.*?</ul>', self.page_html(), flags=re.DOTALL)
        self.assertIsNotNone(attention)
        href = href_of(attention.group(0), r"Show\s+people\s+not\s+signed\s+in")
        self.assertEqual(href, reverse("person_list") + "?sign_in=never")
        self.client.force_login(self.admin_a)
        body = self.client.get(href).content.decode()
        self.assertNotIn("Bea Secret", body)


class SidebarHomesStillWorkTests(Ux55AttackBase):
    def test_every_removed_target_is_still_linked_from_the_sidebar(self):
        html = self.page_html()
        for name in SIDEBAR_HOMES:
            self.assertIn('href="%s"' % reverse(name), html, name)

    def test_every_removed_target_still_opens_for_the_admin(self):
        self.client.force_login(self.admin_a)
        for name in SIDEBAR_HOMES:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_removed_target_pages_do_not_show_org_b_people(self):
        self.client.force_login(self.admin_a)
        for name in ("person_list", "team_list"):
            body = self.client.get(reverse(name)).content.decode()
            self.assertNotIn("Bea Secret", body, name)
            self.assertNotIn("secret-b.exe", body, name)

    def test_manager_cannot_open_the_admin_only_pages_that_the_removed_buttons_led_to(self):
        self.client.force_login(self.manager1)
        for name in ("deployment", "audit_log_list"):
            self.assertIn(self.client.get(reverse(name)).status_code, (302, 403, 404), name)


class RoleAndTenantScopeTests(Ux55AttackBase):
    def test_admin_of_org_b_dashboard_has_no_org_a_names(self):
        html = self.page_html(self.admin_b)
        self.assertNotIn("Erin One", html)
        self.assertNotIn("Customer Care", html)
        self.assertNotIn("Support", html)

    def test_admin_of_org_b_export_link_downloads_only_org_b(self):
        href = href_of(self.page_html(self.admin_b), r"Export\s+CSV")
        self.client.force_login(self.admin_b)
        body = self.client.get(href).content.decode()
        self.assertNotIn("e1@a.test", body)
        self.assertNotIn("Erin One", body)

    def test_admin_of_org_b_cannot_open_org_a_employee_monitoring_by_id(self):
        self.client.force_login(self.admin_b)
        response = self.client.get(reverse("dashboard_employee", args=[self.e1.pk]))
        self.assertIn(response.status_code, (403, 404))
        self.assertNotContains(response, "Erin One", status_code=response.status_code)

    def test_employee_cannot_open_the_admin_dashboard_after_the_change(self):
        self.client.force_login(self.e1)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertIn(response.status_code, (302, 403, 404))
        self.assertNotContains(response, "Export CSV", status_code=response.status_code)

    def test_anonymous_request_gets_no_dashboard_content(self):
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotEqual(response.status_code, 200)
        self.assertNotIn(b"Export CSV", response.content)

    def test_deactivated_admin_gets_no_dashboard_content(self):
        self.admin_a.is_active = False
        self.admin_a.save()
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotEqual(response.status_code, 200)
        self.assertNotIn(b"Export CSV", response.content)

    def test_repeated_dashboard_gets_are_stable_and_change_nothing(self):
        self.client.force_login(self.admin_a)
        before = AuditLog.objects.count()
        first = self.client.get(reverse("dashboard_organization"), {"start": "2026-11-02", "end": "2026-11-02"})
        second = self.client.get(reverse("dashboard_organization"), {"start": "2026-11-02", "end": "2026-11-02"})
        self.assertEqual(first.status_code, 200)
        # The CSRF token is new on every response, and the page shows the current second. Only those may differ.
        def without_csrf(body):
            body = re.sub(rb'(csrfmiddlewaretoken[^>]*value="[^"]*"|X-CSRFToken": "[^"]*")', b"", body)
            return re.sub(rb"\d{2}:\d{2}:\d{2}", b"", body)

        self.assertEqual(without_csrf(first.content), without_csrf(second.content))
        self.assertEqual(AuditLog.objects.count(), before)
