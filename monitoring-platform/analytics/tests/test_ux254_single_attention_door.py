"""UX-254, UX-282, UX-86, UX-136: one door to the Needs attention list, no header badge, jump lands clear of the bar.

Written from the ticket text and ui-ux-standard sections 0 and 6, before reading the implementation.
"""
import re
from pathlib import Path

from django.conf import settings
from django.urls import reverse

from accounts.models import Role
from analytics.tests.test_ux59_attention_links_adversarial import EveryRowBase
from devices.tests.test_error_pc_list_attacks import Base
from analytics.tests.helpers import with_fresh_totals

TOP_BAR_PX = 60
GONE = ("notif", "attn-notif", "attn-badge", "notif-count", "notif-slot")


def links_to_list(html):
    return re.findall(r'<a\b[^>]*href="#attention-title"[^>]*>', html)


@with_fresh_totals
class QuietOrganizationTests(Base):
    """No problem at all: the all-clear state must still have exactly one door and one target."""

    def page(self, query=""):
        self.client.force_login(self.admin_a)
        return self.client.get(reverse("dashboard_organization") + query).content.decode()

    def test_all_clear_page_has_no_link_to_an_empty_list_and_one_target(self):
        page = self.page()
        self.assertEqual(len(links_to_list(page)), 0)  # UX-319: nothing to show, so no link
        self.assertEqual(page.count('id="attention-title"'), 1)

    def test_all_clear_page_has_no_header_badge_in_any_form(self):
        page = self.page()
        for word in GONE:
            self.assertNotIn(word, page, word)

    def test_a_date_range_does_not_bring_the_badge_back(self):
        for query in ("?range=7", "?range=custom&start=2026-01-01&end=2026-01-31", "?range=bogus"):
            with self.subTest(query=query):
                page = self.page(query)
                self.assertNotIn("notif", page)
                self.assertEqual(len(links_to_list(page)), 0)

    def test_header_holds_only_apply_and_refresh(self):
        page = self.page()
        header = re.search(r'<div class="range-bar".*?</header>', page, flags=re.DOTALL).group(0)
        buttons = re.findall(r"<button\b[^>]*>(.*?)</button>", header, flags=re.DOTALL)
        self.assertEqual([b.strip() for b in buttons], ["Apply", "Refresh"])
        self.assertNotIn("#attention", header)

    def test_the_count_tile_shows_zero_and_all_clear_without_a_link(self):
        page = self.page()
        self.assertNotIn('id="kpi-attention-link"', page)
        self.assertRegex(page, r'Needs attention</p>\s*<p class="kpi-value">0</p>\s*<p class="kpi-context">All clear</p>')
        self.assertRegex(page, r'Needs attention</p>\s*<p class="kpi-value">0</p>')


@with_fresh_totals
class BusyOrganizationTests(EveryRowBase):
    def page(self, user=None):
        return self.dashboard(user).content.decode()

    def test_one_door_when_every_row_is_present(self):
        self.assertEqual(len(links_to_list(self.page())), 1)

    def test_target_is_the_summary_and_is_not_hidden_when_the_details_are_closed(self):
        page = self.page()
        self.assertRegex(page, r'<summary\b[^>]*id="attention-title"')
        # The id is on the always-visible summary, never on something inside the part a closed panel hides.
        self.assertNotRegex(page, r'<(span|div|h\d|p)\b[^>]*id="attention-title"')

    def test_tile_number_equals_the_rows_listed(self):
        page = self.page()
        tile = int(re.search(r'Needs attention</p>\s*<p class="kpi-value">(\d+)</p>', page).group(1))
        rows = len(re.findall(r'<li[^>]*><span>.*?</span><a [^>]*class="go"', page, flags=re.DOTALL))
        self.assertEqual((tile, rows), (9, 9))

    def test_the_summary_margin_is_in_the_rule_of_the_summary_and_clears_the_bar(self):
        page = self.page()
        rule = re.search(r"\.attn-summary\s*\{([^}]*)\}", page).group(1)
        margin = int(re.search(r"scroll-margin-top:\s*(\d+)px", rule).group(1))
        self.assertGreater(margin, TOP_BAR_PX)

    def test_the_header_hides_nothing_behind_a_badge_for_the_other_organization(self):
        page = self.page(self.admin_b)
        self.assertNotIn("A-READY", page)
        self.assertNotIn("Rita Ready A", page)
        self.assertEqual(len(links_to_list(page)), 1)

    def test_live_refresh_has_one_door_and_no_badge_slot(self):
        self.client.force_login(self.admin_a)
        live = self.client.get(reverse("dashboard_live")).content.decode()
        self.assertEqual(len(links_to_list(live)), 1)
        for word in GONE:
            self.assertNotIn(word, live, word)

    def test_a_refresh_for_a_quiet_organization_still_has_the_tile_link(self):
        self.client.force_login(self.admin_b)
        live = self.client.get(reverse("dashboard_live")).content.decode()
        self.assertEqual(len(links_to_list(live)), 1)


class AccessTests(Base):
    def test_anonymous_gets_no_dashboard(self):
        response = self.client.get(reverse("dashboard_organization"))
        self.assertIn(response.status_code, (302, 403, 404))
        self.assertNotIn(b"attention-title", response.content)

    def test_employee_and_manager_do_not_get_the_admin_dashboard(self):
        for role in (Role.EMPLOYEE, Role.MANAGER):
            with self.subTest(role=role):
                user = self.person(f"Someone {role}", role=role)
                response = self.dashboard(user)
                self.assertNotEqual(response.status_code, 200)
                self.assertNotIn(b"attention-title", response.content)


class LeftoversTests(Base):
    def test_the_badge_template_is_gone_and_nothing_includes_it(self):
        root = Path(settings.BASE_DIR)
        self.assertFalse((root / "templates/analytics/_attention_badge.html").exists())
        for path in list((root / "templates").rglob("*.html")) + list((root / "static").rglob("*.*")):
            text = path.read_text(encoding="utf-8", errors="ignore")
            for word in ("_attention_badge", "attn-notif", "attn-badge", "notif-count"):
                self.assertNotIn(word, text, f"{word} in {path.name}")
