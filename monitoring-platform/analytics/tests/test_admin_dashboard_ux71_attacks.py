"""UX-71 attacks: the Admin dashboard Employees table box (keyboard, name column, height, columns).

Also checks that the box never shows another organization's people, or anyone to a role that
may not see it, and that the queue count that was cut from the table still has a home.
"""
import re

from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_user
from analytics.tests.helpers import make_device
from analytics.tests.test_dashboards import RANGE, DashboardTestCase

COLUMN_COUNT = 7
OWN_NAMES = ("Erin One", "Eli Two", "Eve Three", "Ed Four")


def employees_section(html):
    """Everything inside the Employees section of the dashboard."""
    start = html.index('id="employee-monitoring"')
    return html[start:html.index("</section>", start)]


def body_rows(html):
    section = employees_section(html)
    body = section[section.index("<tbody>"):section.index("</tbody>")]
    return re.findall(r"<tr>(.*?)</tr>", body, re.S)


def css_rules(html):
    """(position, selector, declarations) for every CSS rule on the page, in document order."""
    rules = []
    for style in re.finditer(r"<style>(.*?)</style>", html, re.S):
        css = re.sub(r"/\*.*?\*/", lambda found: " " * len(found.group(0)), style.group(1), flags=re.S)
        for rule in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
            rules.append((style.start(1) + rule.start(), rule.group(1).strip(), rule.group(2)))
    return rules


class ScrollBoxTestCase(DashboardTestCase):
    def html(self, user=None, **query):
        page = self.get(user or self.admin_a, "dashboard_organization", **query)
        self.assertEqual(page.status_code, 200)
        return page.content.decode()


class WhoSeesTheTableTests(ScrollBoxTestCase):
    def test_admin_sees_own_people_and_no_one_from_another_organization(self):
        section = employees_section(self.html())
        for name in OWN_NAMES:
            self.assertIn(name, section)
        self.assertNotIn("Bea Secret", section)

        other = employees_section(self.html(self.admin_b))
        self.assertIn("Bea Secret", other)
        for name in OWN_NAMES:
            self.assertNotIn(name, other)

    def test_organization_id_in_the_query_is_ignored(self):
        section = employees_section(
            self.html(organization_id=self.org_b.pk, organization=self.org_b.pk, employee_id=self.e_b.pk)
        )
        self.assertIn("Erin One", section)
        self.assertNotIn("Bea Secret", section)

    def test_background_refresh_request_is_scoped_to_the_own_organization(self):
        self.client.force_login(self.admin_b)
        page = self.client.get(reverse("dashboard_organization"), RANGE, HTTP_HX_REQUEST="true")
        section = employees_section(page.content.decode())
        self.assertIn("Bea Secret", section)
        self.assertNotIn("Erin One", section)

    def test_other_roles_get_no_table_and_no_names(self):
        for user in (self.manager1, self.e1, self.super_admin):
            with self.subTest(role=user.role):
                page = self.get(user, "dashboard_organization")
                self.assertIn(page.status_code, (403, 404))
                for hidden in (b"emp-scroll", b"Eve Three", b"Ed Four"):
                    self.assertNotIn(hidden, page.content)

    def test_signed_out_refresh_gets_no_table(self):
        page = self.client.get(reverse("dashboard_organization"), HTTP_HX_REQUEST="true")
        # How the sign-in is asked for is not part of UX-71: only that nothing from the table comes back.
        self.assertNotIn(b"live-table", page.content)
        self.assertNotIn(self.e1.full_name.encode(), page.content)


class BoxNameAndFocusTests(ScrollBoxTestCase):
    def test_box_name_points_at_exactly_one_heading_that_says_employees(self):
        html = self.html()
        self.assertEqual(html.count('id="employees-title"'), 1)
        self.assertRegex(html, r'<h2 id="employees-title">Employees</h2>')
        self.assertEqual(html.count('id="emp-scroll"'), 1)

    def test_the_whole_table_is_inside_the_focusable_box(self):
        section = employees_section(self.html())
        box = section.index('id="emp-scroll"')
        table = section.index('<table class="live-table">')
        self.assertNotIn("</div>", section[box:table])
        self.assertIn('tabindex="0"', section[box:table])

    def test_filtered_view_and_its_refresh_keep_the_focusable_named_box(self):
        for group in ("active", "paused", "inactive", "not-a-group"):
            with self.subTest(group=group):
                self.client.force_login(self.admin_a)
                page = self.client.get(
                    reverse("dashboard_organization"), {**RANGE, "group": group}, HTTP_HX_REQUEST="true"
                )
                section = employees_section(page.content.decode())
                tag = re.search(r'<div[^>]*id="emp-scroll"[^>]*>', section).group(0)
                for attribute in ('tabindex="0"', 'role="region"', 'aria-labelledby="employees-title"'):
                    self.assertIn(attribute, tag)

    def test_filter_with_no_match_spans_all_columns(self):
        section = employees_section(self.html(group="active"))
        self.assertIn(f'<td colspan="{COLUMN_COUNT}"', section)


class NoHeightLimitTests(ScrollBoxTestCase):
    def test_every_employee_is_in_the_table(self):
        for number in range(30):
            make_user(f"extra{number}@a.test", Role.EMPLOYEE, self.org_a, f"Extra Person {number:02d}")
        self.assertEqual(len(body_rows(self.html())), 34)  # the four from the fixtures plus thirty

    def test_box_does_not_use_the_340_px_list_class(self):
        tag = re.search(r'<div[^>]*id="emp-scroll"[^>]*>', self.html()).group(0)
        self.assertNotIn("scroll-y", tag)

    def test_shared_table_wrap_rules_cannot_override_the_box(self):
        # .table-wrap sets a 340 px height, and "overflow-x: visible" on phones. Both rules have the same
        # weight as .emp-scroll, so the page rule wins only if it comes later and states both properties.
        rules = css_rules(self.html())
        shared = [position for position, selector, _ in rules if selector.endswith(".table-wrap")]
        own = [(position, body) for position, selector, body in rules if selector == ".emp-scroll"]
        self.assertTrue(shared)
        self.assertEqual(len(own), 1)
        position, body = own[0]
        self.assertGreater(position, max(shared))
        self.assertIn("max-height: none", body)
        self.assertIn("overflow-x: auto", body)


class NameColumnTests(ScrollBoxTestCase):
    def test_pinned_cells_have_a_solid_token_background(self):
        # Without a background the scrolled columns show through the name.
        rules = css_rules(self.html())
        cell = " ".join(body for _, selector, body in rules if selector == ".live-table td.live-name")
        head = " ".join(body for _, selector, body in rules if selector == ".live-table th")
        self.assertIn("background: var(--c-surface)", cell)
        self.assertIn("background: var(--c-bg)", head)

    def test_a_long_name_without_spaces_can_wrap_in_the_pinned_column(self):
        # The phone box is about 298 px wide. A pinned column wider than that covers every other column,
        # and scrolling cannot move it. Measured in a browser at 375 px: a 33 character name such as
        # "priyanka.venkataraman@company.com" makes the column 291 px, and no other column can be seen.
        # "overflow-wrap: break-word" does not shrink a table column, so it does not count.
        rules = css_rules(self.html())
        name_rules = " ".join(body for _, selector, body in rules if ".live-name" in selector)
        self.assertRegex(name_rules, r"overflow-wrap:\s*anywhere|word-break:\s*(break-all|break-word)")

    def test_long_status_words_may_wrap(self):
        # "Approved - Waiting for employee" on one line pushed Activity off a 1440 px page.
        rules = css_rules(self.html())
        wrapping = [sel for _, sel, body in rules if "td:nth-child(2)" in sel and "white-space: normal" in body]
        self.assertTrue(any(".status" in sel for sel in wrapping))

    def test_a_long_program_name_wraps_inside_150_px(self):
        # UX-150 and UX-163: cut with an ellipsis, the full name could only be read with a mouse.
        rules = css_rules(self.html())
        body = " ".join(body for _, sel, body in rules if sel.strip() == ".live-window")
        self.assertRegex(body, r"max-width:\s*150px")
        self.assertIn("overflow-wrap: anywhere", body)
        self.assertNotIn("ellipsis", body)
        self.assertNotIn("nowrap", body)


class RowContentTests(ScrollBoxTestCase):
    def test_every_pc_state_fills_the_same_columns(self):
        online = make_device(self.e1)
        online.last_seen_at = timezone.now()
        online.focus_app = "chrome.exe"
        online.save()
        uploading = make_device(self.e2)
        uploading.last_seen_at = timezone.now()
        uploading.queue_depth = 4321
        uploading.save()
        make_device(self.e3)  # never seen, so offline; e4 has no PC at all

        rows = body_rows(self.html())

        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertEqual(len(re.findall(r"<td[ >]", row)), COLUMN_COUNT)
            self.assertEqual(row.count('class="live-name"'), 1)
            self.assertTrue(row.strip().startswith('<td class="live-name">'))
        uploading_row = next(row for row in rows if "Eli Two" in row)
        self.assertIn("Not started", uploading_row)
        self.assertNotIn("4321", uploading_row)

    def test_queue_count_cut_from_the_table_is_still_on_the_person_page(self):
        device = make_device(self.e1)
        device.last_seen_at = timezone.now()
        device.queue_depth = 4321
        device.save()
        self.client.force_login(self.admin_a)
        page = self.client.get(reverse("person_detail", args=[self.e1.pk]))
        self.assertContains(page, "<td>4321</td>", html=True)

    def test_name_and_app_with_markup_are_escaped(self):
        user = make_user("x@a.test", Role.EMPLOYEE, self.org_a, '"><script>alert(1)</script>')
        device = make_device(user)
        device.last_seen_at = timezone.now()
        device.focus_app = '" onmouseover="alert(2)'
        device.save()

        section = employees_section(self.html())

        self.assertNotIn("<script>alert(1)", section)
        self.assertNotIn('onmouseover="alert(2)', section)
        self.assertIn("&lt;script&gt;alert(1)", section)

    def test_window_title_is_not_shown_in_the_table_or_its_tooltips(self):
        device = make_device(self.e1)
        device.last_seen_at = timezone.now()
        device.focus_app = "winword.exe"
        device.focus_title = "Private resignation letter"
        device.save()

        section = employees_section(self.html())

        self.assertIn("winword.exe", section)
        self.assertNotIn("Private resignation letter", section)
