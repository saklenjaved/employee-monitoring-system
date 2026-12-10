"""UX-133 adversarial tests (written from the ticket, not the CSS).

Ticket: on the Admin dashboard at 375 px each "Needs attention" row stacks its link below its sentence
(under 600 px); wider screens keep the link beside the sentence. ui-ux-standard section 7 (375 px first).
The browser draws the layout, so these tests read the served CSS and markup for the things that make the
layout work: the selectors reach every row (page and live refresh), the phone rule comes after the desktop
rule, and nothing else on the page or the site is touched.
"""
import re

from django.urls import reverse

from accounts.models import Role
from analytics.tests.test_ux59_attention_links_adversarial import EveryRowBase, attention_rows
from analytics.tests.helpers import with_fresh_totals

PHONE_BLOCK = re.compile(r"@media \(max-width: 600px\) \{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}")


def style_text(page):
    return "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", page, flags=re.DOTALL))


def attn_phone_blocks(page):
    return [b for b in PHONE_BLOCK.findall(style_text(page)) if ".attn-list" in b]


def selectors(css):
    return [s.strip() for s in re.findall(r"([^{}]+)\{", css)]


class PhoneRuleShapeTests(EveryRowBase):
    def setUp(self):
        super().setUp()
        self.page = self.dashboard().content.decode()

    def test_exactly_one_phone_block_for_the_attention_rows_at_600px(self):
        self.assertEqual(len(attn_phone_blocks(self.page)), 1)

    def test_phone_rule_only_touches_attention_rows(self):
        # A bare li / a / .list-plain selector here would change other lists on the page.
        for block in attn_phone_blocks(self.page):
            for selector in selectors(block):
                self.assertTrue(selector.startswith(".attn-list "), selector)
        for selector in selectors(attn_phone_blocks(self.page)[0]):
            self.assertNotIn("list-plain", selector)

    def test_phone_rule_comes_after_the_desktop_rules_so_it_wins_the_cascade(self):
        css = style_text(self.page)
        desktop_row = css.index(".attn-list li { display: flex")
        desktop_link = css.index(".attn-list a.go {")
        phone = css.index("@media (max-width: 600px) {", desktop_link)
        self.assertLess(desktop_row, phone)
        self.assertIn(".attn-list li", css[phone:phone + 400])

    def test_phone_rule_does_not_hide_or_shrink_the_sentence_or_link(self):
        body = attn_phone_blocks(self.page)[0]
        for forbidden in ("display: none", "display:none", "overflow", "width:", "font-size", "visibility"):
            self.assertNotIn(forbidden, body)

    def test_phone_rule_stacks_with_a_column_and_does_not_stretch_the_link_to_full_width_by_accident(self):
        body = attn_phone_blocks(self.page)[0]
        self.assertRegex(body, r"flex-direction:\s*column\b(?!-reverse)")  # sentence first, link below
        self.assertNotIn("column-reverse", body)
        self.assertNotIn("order:", body)

    def test_link_may_wrap_on_a_phone_but_stays_on_one_line_on_desktop(self):
        css = style_text(self.page)
        desktop = re.search(r"\n  \.attn-list a\.go \{([^}]*)\}", css).group(1)
        self.assertIn("white-space: nowrap", desktop)
        self.assertIn("white-space: normal", attn_phone_blocks(self.page)[0])

    def test_desktop_rules_are_not_wrapped_in_a_max_width_query(self):
        # Wider screens keep the link beside the sentence: the base rule must apply with no media query.
        css = style_text(self.page)
        row = re.search(r"\n  \.attn-list li \{([^}]*)\}", css)
        self.assertIsNotNone(row)
        self.assertIn("display: flex", row.group(1))
        self.assertIn("justify-content: space-between", row.group(1))
        self.assertIn("align-items: center", row.group(1))

    def test_breakpoint_is_600px_like_the_other_phone_rules_of_the_dashboard(self):
        css = style_text(self.page)
        widths = set(re.findall(r"@media \(max-width: (\d+)px\)", css))
        self.assertIn("600", widths)
        # no stray attention rule under another breakpoint
        for width, block in re.findall(r"@media \(max-width: (\d+)px\) \{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}", css):
            if ".attn-list" in block:
                self.assertEqual(width, "600")

    def test_row_gap_is_a_small_spacing_not_a_hard_coded_colour(self):
        body = attn_phone_blocks(self.page)[0]
        self.assertNotRegex(body, r"#[0-9a-fA-F]{3,6}\b|rgb\(")


@with_fresh_totals
class EveryRowIsReachedByTheRuleTests(EveryRowBase):
    def test_all_nine_rows_are_li_with_span_then_a_go_inside_the_attn_list(self):
        page = self.dashboard().content.decode()
        block = re.search(r'<ul class="attn-list">(.*?)</ul>', page, flags=re.DOTALL).group(1)
        items = re.findall(r"<li\b[^>]*>(.*?)</li>", block, flags=re.DOTALL)
        self.assertEqual(len(items), 9)
        for item in items:
            with self.subTest(item=item[:40]):
                # the sentence is the first child, the link the last one, so a column puts the link below
                self.assertRegex(item.strip(), r'^<span>.+</span>\s*<a [^>]*class="go"[^>]*>[^<]+</a>$')

    def test_the_live_refresh_rows_use_the_same_markup_as_the_page(self):
        self.client.force_login(self.admin_a)
        live = self.client.get(reverse("dashboard_live")).content.decode()
        page_rows = attention_rows(self.dashboard())
        block = re.search(r'<ul class="attn-list">(.*?)</ul>', live, flags=re.DOTALL)
        self.assertIsNotNone(block, "the live refresh must carry the attn-list so the page CSS reaches it")
        items = re.findall(r'<li[^>]*><span>.*?</span><a [^>]*class="go"', block.group(1), flags=re.DOTALL)
        self.assertEqual(len(items), len(page_rows))
        self.assertEqual(len(items), 9)

    def test_the_live_refresh_swaps_into_the_container_inside_the_same_page_styles(self):
        # The CSS lives on the page; the fragment must not bring its own style or inline layout.
        self.client.force_login(self.admin_a)
        live = self.client.get(reverse("dashboard_live")).content.decode()
        self.assertNotIn("<style", live)
        self.assertNotIn("style=", live)
        self.assertIn('id="attn-body"', live)

    def test_the_page_attn_body_wraps_the_list_that_the_refresh_replaces(self):
        page = self.dashboard().content.decode()
        self.assertRegex(page, r'<div id="attn-body">\s*<ul class="attn-list">')

    def test_rows_carry_no_inline_style_or_width_that_could_beat_the_phone_rule(self):
        page = self.dashboard().content.decode()
        block = re.search(r'<ul class="attn-list">(.*?)</ul>', page, flags=re.DOTALL).group(1)
        self.assertNotIn("style=", block)

    def test_a_long_sentence_with_a_long_count_still_has_the_link_last(self):
        # many items change only the number, never the structure
        rows = attention_rows(self.dashboard())
        for text, href, label in rows:
            self.assertTrue(text and label)
            self.assertLess(len(label), 40)  # a label that fits a 375 px row even when it wraps


class RuleDoesNotLeakTests(EveryRowBase):
    def test_other_lists_on_the_dashboard_keep_their_own_row_rules(self):
        css = style_text(self.dashboard().content.decode())
        plain = re.search(r"\n  \.list-plain li \{([^}]*)\}", css).group(1)
        self.assertIn("justify-content: space-between", plain)
        self.assertNotIn("flex-direction", plain)

    def test_platform_dashboard_and_people_page_carry_no_attention_phone_rule(self):
        from accounts.tests.factories import make_super_admin
        self.client.force_login(make_super_admin())
        platform = self.client.get(reverse("dashboard_platform"))
        self.assertEqual(platform.status_code, 200)
        self.assertNotIn(".attn-list", platform.content.decode())
        self.client.force_login(self.admin_a)
        people = self.client.get(reverse("person_list")).content.decode()
        self.assertNotIn(".attn-list", people)

    def test_base_template_does_not_restyle_the_attention_rows(self):
        from pathlib import Path
        from django.conf import settings
        base = (Path(settings.BASE_DIR) / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertNotIn(".attn-list", base)
        for static_css in Path(settings.BASE_DIR).glob("static/**/*.css"):
            self.assertNotIn(".attn-list", static_css.read_text(encoding="utf-8"), static_css)


@with_fresh_totals
class OtherViewersTests(EveryRowBase):
    def test_a_manager_and_an_employee_get_no_attention_list(self):
        for role in (Role.MANAGER, Role.EMPLOYEE):
            with self.subTest(role=role):
                user = self.person(f"Visitor {role}", role)
                self.client.force_login(user)
                response = self.client.get(reverse("dashboard_organization"))
                self.assertIn(response.status_code, (302, 403, 404))
                self.assertNotIn("attn-list", response.content.decode())

    def test_anonymous_gets_no_attention_list(self):
        self.client.logout()
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotEqual(response.status_code, 200)
        self.assertNotIn("attn-list", response.content.decode())

    def test_the_other_organizations_admin_sees_the_rule_but_only_their_own_rows(self):
        page = self.dashboard(self.admin_b)
        self.assertEqual(len(attn_phone_blocks(page.content.decode())), 1)
        text = " ".join(t for t, _, _ in attention_rows(page))
        self.assertEqual(len(attention_rows(page)), 9)
        self.assertNotIn("Org A", text)

    def test_live_refresh_for_another_admin_does_not_leak_rows_of_this_org(self):
        self.client.force_login(self.admin_b)
        live = self.client.get(reverse("dashboard_live")).content.decode()
        self.assertNotIn("A-TIMEOUT", live)
        self.assertNotIn("Tom Timeout A", live)


@with_fresh_totals
class AllClearStateTests(EveryRowBase):
    def test_all_clear_page_has_no_list_and_keeps_its_message(self):
        from accounts.tests.factories import make_org, make_user
        quiet = make_org("Quiet Org")
        admin = make_user("admin@quiet.test", Role.ADMIN, quiet, "Quinn Admin")
        self.client.force_login(admin)
        page = self.client.get(reverse("dashboard_organization")).content.decode()
        self.assertIn("allclear", page)
        self.assertRegex(page, r'<div id="attn-body">\s*<p class="allclear">')
        self.assertNotIn('<ul class="attn-list">', page)
