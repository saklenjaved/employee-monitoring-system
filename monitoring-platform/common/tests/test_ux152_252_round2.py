"""UX-152 and UX-252, round two: reviewer questions (a) to (d).

Intent (ticket lines): focus in the page must not land under the 60 px sticky top bar; focus in the top bar
or sidebar must not move the page (UX-150); an in-page jump lands clear of the bar. These read rendered
HTML and CSS text, so the live paint still needs a browser check.
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user

TOP_BAR_PX = 60


def strip_comments(html):
    return re.sub(r"/\*.*?\*/", "", html, flags=re.DOTALL)


def css_blocks(html):
    """Yield (media_query_or_empty, selector, body) for each simple rule in the first <style> of base."""
    css = "".join(re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.DOTALL))
    css = strip_comments(css)
    media = ""
    depth_media = None
    depth = 0
    out = []
    i = 0
    token = ""
    while i < len(css):
        ch = css[i]
        if ch == "{":
            selector = token.strip()
            if selector.startswith("@media"):
                media = selector
                depth_media = depth
            else:
                end = css.index("}", i)
                out.append((media if depth_media is not None and depth > depth_media else "", selector, css[i + 1:end]))
                i = end
                token = ""
                i += 1
                continue
            depth += 1
            token = ""
        elif ch == "}":
            depth -= 1
            if depth_media is not None and depth <= depth_media:
                depth_media = None
                media = ""
            token = ""
        else:
            token += ch
        i += 1
    return out


class Round2(TestCase):
    @classmethod
    def setUpTestData(cls):
        org = make_org("Round2 Org")
        cls.admin = make_user("admin@round2.test", Role.ADMIN, org)
        cls.employee = make_user("emp@round2.test", Role.EMPLOYEE, org)

    def page(self, name, user=None):
        self.client.force_login(user or self.admin)
        response = self.client.get(reverse(name), secure=True, follow=True)
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    # (a) the top bar and sidebar sit outside .content
    def test_a_top_bar_and_sidebar_close_before_the_content_element_opens(self):
        html = self.page("deployment")
        main_at = html.index('<main class="content"')
        self.assertLess(html.index("</header>"), main_at)
        self.assertLess(html.index("</aside>"), main_at)

    def test_a_no_control_in_the_top_bar_or_sidebar_is_inside_content(self):
        html = self.page("deployment")
        content = html[html.index('<main class="content"'):html.index("</main>")]
        self.assertNotIn('class="topbar"', content)
        self.assertNotIn('class="sidebar"', content)
        self.assertNotIn("data-theme-toggle", content)

    # (b) the bar is 60 px at every width
    def test_b_no_media_query_changes_the_top_bar_height(self):
        html = self.page("deployment")
        heights = [(m, s, b) for m, s, b in css_blocks(html) if ".topbar" in s and re.search(r"(^|[;\s])(min-|max-)?height\s*:", b)]
        self.assertEqual([(s, re.search(r"height:\s*(\d+)px", b).group(1)) for _, s, b in heights], [(".topbar", "60")])
        self.assertEqual(heights[0][0], "")  # the 60 px is the base rule, not inside a media query

    def test_b_the_offset_is_more_than_the_bar_with_room_for_a_focus_ring(self):
        html = self.page("deployment")
        offset = int(re.search(r"\.content :is\([^)]*\)\s*\{\s*scroll-margin-top:\s*(\d+)px", strip_comments(html)).group(1))
        self.assertGreaterEqual(offset - TOP_BAR_PX, 8)

    # (c) sign-in page
    def test_c_sign_in_has_no_top_bar_and_the_rule_text_is_the_same_as_in_the_app(self):
        self.client.logout()
        auth = self.client.get(reverse("login"), secure=True).content.decode()
        self.assertNotIn('<header class="topbar"', auth)
        app = self.page("deployment")
        rule = re.search(r"\.content :is\([^)]*\)\s*\{[^}]*\}", strip_comments(app)).group(0)
        self.assertIn(rule, strip_comments(auth))

    def test_c_sign_in_page_declares_no_scroll_margin_of_its_own(self):
        self.client.logout()
        auth = strip_comments(self.client.get(reverse("login"), secure=True).content.decode())
        offsets = re.findall(r"scroll-margin-top:\s*(\d+)px", auth)
        self.assertEqual(offsets, ["80", "80"])  # only the two shared rules, none of its own

    # (d) every in-page jump has a target
    def test_d_every_same_page_hash_link_on_the_admin_dashboard_has_a_target(self):
        html = self.page("dashboard")
        ids = set(re.findall(r'\bid="([^"]+)"', html))
        for target in re.findall(r'href="#([A-Za-z][^"]*)"', html):
            with self.subTest(target=target):
                self.assertIn(target, ids)

    def test_d_every_hash_link_into_the_deployment_page_has_a_target_there(self):
        dashboard = self.page("dashboard")
        deployment_ids = set(re.findall(r'\bid="([^"]+)"', self.page("deployment")))
        for path, target in re.findall(r'href="([^"#]*)(?:\?[^"#]*)?#([A-Za-z][^"]*)"', dashboard):
            if path == reverse("deployment"):
                self.assertIn(target, deployment_ids)

    def test_d_employee_dashboard_hash_links_have_targets(self):
        html = self.page("dashboard", self.employee)
        ids = set(re.findall(r'\bid="([^"]+)"', html))
        for target in re.findall(r'href="#([A-Za-z][^"]*)"', html):
            with self.subTest(target=target):
                self.assertIn(target, ids)

    # Jump targets that are not controls: the shared rule must cover their tag (UX-292)
    def test_non_control_jump_targets_clear_the_top_bar(self):
        shared = strip_comments(self.page("deployment"))
        rule = re.search(r"\.content \[id\]:is\(([^)]*)\) \{[^}]*scroll-margin-top:\s*(\d+)px", shared)
        self.assertIsNotNone(rule, "no shared scroll-margin rule for jump-target sections")
        covered = [name.strip() for name in rule.group(1).split(",")]
        self.assertGreater(int(rule.group(2)), TOP_BAR_PX)
        for template, target in [("analytics/organization.html", "employee-monitoring"), ("devices/_monitoring_card.html", "monitoring")]:
            source = strip_comments(Path(settings.BASE_DIR, "templates", template).read_text(encoding="utf-8"))
            tag = re.search(r'<(\w+)[^>]*\bid="' + re.escape(target) + '"', source)
            self.assertIsNotNone(tag, f"#{target} not found in {template}")
            self.assertIn(tag.group(1), covered, f"<{tag.group(1)} id={target}> in {template} is not covered")
