"""UX-137 adversarial tests: "Needs attention" is an h2 inside the summary; the count is outside its name.

Written from the ticket and ui-ux-standard section 6 (structure, labels, live updates), not from the template.
"""
import re

from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_super_admin
from analytics.tests.test_ux59_attention_links_adversarial import EveryRowBase
from devices.tests.test_error_pc_list_attacks import Base
from analytics.tests.helpers import with_fresh_totals


def heading_levels(page):
    return [int(level) for level in re.findall(r"<h([1-6])\b", page)]


def outline_is_orderly(levels):
    """No heading skips a level downward (h1 then h3 is a skip)."""
    return all(later <= earlier + 1 for earlier, later in zip(levels, levels[1:]))


class DashboardWithRowsTests(EveryRowBase):
    def page(self):
        return self.dashboard().content.decode()

    def summary(self):
        return re.search(r'<summary[^>]*id="attention-title"[^>]*>(.*?)</summary>', self.page(), flags=re.DOTALL).group(1)

    def test_the_page_has_exactly_one_needs_attention_heading(self):
        names = re.findall(r"<h[1-6][^>]*>\s*Needs attention\s*</h[1-6]>", self.page())
        self.assertEqual(len(names), 1)

    def test_the_heading_name_is_exactly_the_title_with_the_count_next_to_it(self):
        summary = self.summary()
        heading = re.search(r"<h2[^>]*>(.*?)</h2>", summary, flags=re.DOTALL).group(1)
        self.assertEqual(heading.strip(), "Needs attention")
        self.assertRegex(summary, r"</h2>\s*<span id=\"attn-state\">\s*</span>")  # no count in the bar (UX-286)

    def test_the_summary_holds_one_heading_and_no_other_heading(self):
        self.assertEqual(len(re.findall(r"<h[1-6]\b", self.summary())), 1)

    def test_the_summary_id_is_unique_and_the_kpi_link_still_targets_it(self):
        page = self.page()
        self.assertEqual(page.count('id="attention-title"'), 1)
        self.assertIn('id="kpi-attention-link" href="#attention-title"', page)

    def test_the_heading_has_no_id_of_its_own_that_could_clash(self):
        self.assertNotRegex(self.page(), r'<h2[^>]*class="attn-title"[^>]*id=')

    def test_heading_levels_never_skip_and_page_has_one_h1(self):
        levels = heading_levels(self.page())
        self.assertEqual(levels.count(1), 1)
        self.assertTrue(outline_is_orderly(levels), levels)

    def test_the_section_keeps_its_landmark_name(self):
        self.assertIn('<section class="section attn" aria-label="Needs attention">', self.page())

    def test_the_heading_style_resets_the_browser_margin(self):
        css = re.search(r"\.attn-title\s*\{([^}]*)\}", self.page()).group(1)
        self.assertRegex(css, r"margin:\s*0")

    def test_the_live_refresh_does_not_inject_a_heading_or_duplicate_ids(self):
        self.client.force_login(self.admin_a)
        partial = self.client.get(reverse("dashboard_live")).content.decode()
        self.assertEqual(re.findall(r"<h[1-6]\b", partial), [])
        self.assertNotIn('id="attention-title"', partial)
        self.assertEqual(partial.count('id="attn-state"'), 1)
        self.assertEqual(partial.count('id="attn-body"'), 1)
        self.assertNotIn("9 open", partial)

    def test_repeated_live_refreshes_swap_only_the_count_so_the_heading_cannot_multiply(self):
        self.client.force_login(self.admin_a)
        first = self.client.get(reverse("dashboard_live")).content.decode()
        second = self.client.get(reverse("dashboard_live")).content.decode()
        for partial in (first, second):
            self.assertNotIn("Needs attention</h", partial)
            self.assertNotIn("attn-title", partial)

    def test_the_other_organizations_count_never_reaches_the_heading_area(self):
        # Org B has the same 9 rows; Org A's number must not double.
        self.assertNotIn("open", self.summary().split("</h2>")[1])
        self.assertNotIn("18", self.summary())


@with_fresh_totals
class AllClearTests(Base):
    def test_all_clear_keeps_the_h2_and_shows_the_words_all_clear_outside_it(self):
        page = self.dashboard().content.decode()
        summary = re.search(r'<summary[^>]*id="attention-title"[^>]*>(.*?)</summary>', page, flags=re.DOTALL).group(1)
        heading = re.search(r"<h2[^>]*>(.*?)</h2>", summary, flags=re.DOTALL).group(1)
        self.assertEqual(heading.strip(), "Needs attention")
        self.assertIn("All clear", summary)
        self.assertNotIn("All clear", heading)

    def test_the_live_partial_when_all_clear_has_no_heading(self):
        self.client.force_login(self.admin_a)
        partial = self.client.get(reverse("dashboard_live")).content.decode()
        self.assertEqual(re.findall(r"<h[1-6]\b", partial), [])
        self.assertIn("All clear", partial)


class OtherRolesUnaffectedTests(Base):
    def test_manager_and_employee_dashboards_have_no_needs_attention_heading(self):
        manager = self.person("Max Manager", Role.MANAGER)
        employee = self.person("Eve Employee")
        for user, name in ((manager, "dashboard_teams"), (employee, "dashboard_me")):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                page = self.client.get(reverse(name)).content.decode()
                self.assertNotIn("attn-title", page)
                self.assertNotIn('id="attention-title"', page)
                self.assertEqual(heading_levels(page).count(1), 1)

    def test_super_admin_dashboard_has_no_needs_attention_summary_heading(self):
        self.client.force_login(make_super_admin("root@x.test"))
        page = self.client.get(reverse("dashboard_platform")).content.decode()
        self.assertNotIn('id="attention-title"', page)
        self.assertNotRegex(page, r"<h2 class=\"attn-title\">")

    def test_the_admin_partial_is_forbidden_to_a_manager_and_an_employee(self):
        for user in (self.person("Max Manager", Role.MANAGER), self.person("Eve Employee")):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(reverse("dashboard_live"))
                self.assertIn(response.status_code, (302, 403, 404))
                self.assertNotIn(b"attn-count", response.content)
