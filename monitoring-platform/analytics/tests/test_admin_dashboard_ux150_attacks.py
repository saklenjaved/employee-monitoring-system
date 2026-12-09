"""UX-150 attacks: the Admin dashboard Employees table in a narrow box.

UX-150: no column may be out of reach at 1280 and 768 px. Rows that stack lose their column headings,
so every value must carry the right label, also after the 30 second refresh and in filtered views.
The pinned column (UX-151) is covered in test_admin_dashboard_ux151_pinned_edge.py.

These tests read the markup and the CSS text. They cannot measure widths or paint pixels, so whether
the table fits its box has to be checked in a browser.
"""
import re
from html.parser import HTMLParser

from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.tests.helpers import make_device
from analytics.tests.test_dashboards import RANGE, DashboardTestCase

# Hand-written from the screen: the name cell is the row's heading, the other six need a label.
LABELS = [None, "Status", "Current window", "Last seen", "Application time", "Productive", "Activity"]
HEADERS = ["Employee"] + LABELS[1:]


class EmployeesTable(HTMLParser):
    """The headings and the body rows of the Employees table. Each cell is (attributes, visible text)."""

    def __init__(self, html):
        super().__init__()
        self.headers, self.rows = [], []
        self._inside, self._cell = False, None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table" and attrs.get("class") == "live-table":
            self._inside = True
        elif self._inside and tag == "tr":
            self.rows.append([])
        elif self._inside and tag in ("th", "td"):
            self._cell = (tag, attrs, [])

    def handle_data(self, data):
        if self._cell:
            self._cell[2].append(data)

    def handle_endtag(self, tag):
        if tag == "table":
            self._inside = False
        elif self._cell and tag == self._cell[0]:
            kind, attrs, parts = self._cell
            text = " ".join("".join(parts).split())
            if kind == "th":
                self.headers.append(text)
            else:
                self.rows[-1].append((attrs, text))
            self._cell = None

    @property
    def body(self):
        return [row for row in self.rows if row]


def without_comments(html):
    css = " ".join(re.findall(r"<style>(.*?)</style>", html, re.S))
    return re.sub(r"/\*.*?\*/", " ", css, flags=re.S)


def narrow_box_blocks(css):
    """(max width in px, rules) for every @container block that styles the Employees table."""
    blocks = []
    for found in re.finditer(r"@container \(max-width: (\d+)px\) \{", css):
        depth, end = 1, found.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        body = css[found.end():end - 1]
        if ".live-table" in body:
            blocks.append((int(found.group(1)), body))
    return blocks


def declarations(css, selector):
    """The declarations of every rule that lists exactly this selector."""
    found = []
    for rule in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        if selector in [part.strip() for part in rule.group(1).split(",")]:
            found.append(rule.group(2))
    return " ".join(found)


class LayoutTestCase(DashboardTestCase):
    def html(self, user=None, refresh=False, **query):
        self.client.force_login(user or self.admin_a)
        extra = {"HTTP_HX_REQUEST": "true"} if refresh else {}
        page = self.client.get(reverse("dashboard_organization"), {**RANGE, **query}, **extra)
        self.assertEqual(page.status_code, 200)
        return page.content.decode()

    def add_every_pc_state(self):
        """Erin online, Eli uploading, Eve offline, Ed with no PC."""
        online = make_device(self.e1)
        online.last_seen_at = timezone.now()
        online.focus_app = "winword.exe"
        online.save()
        uploading = make_device(self.e2)
        uploading.last_seen_at = timezone.now()
        uploading.queue_depth = 3
        uploading.save()
        make_device(self.e3)

    def assert_every_cell_is_labelled(self, rows):
        for row in rows:
            self.assertEqual([attrs.get("data-label") for attrs, _ in row], LABELS)


class StackedRowLabelTests(LayoutTestCase):
    def test_every_value_is_labelled_with_the_heading_it_replaces(self):
        self.add_every_pc_state()
        table = EmployeesTable(self.html())

        self.assertEqual(table.headers, HEADERS)
        self.assertEqual(len(table.body), 4)
        self.assert_every_cell_is_labelled(table.body)

    def test_a_label_sits_on_its_own_value_not_on_a_neighbour(self):
        self.add_every_pc_state()
        rows = EmployeesTable(self.html()).body
        erin = next(row for row in rows if row[0][1] == "Erin One")
        values = {attrs.get("data-label"): text for attrs, text in erin[1:]}

        self.assertEqual(values["Status"], "Not started")  # a PC is connected, monitoring is not started yet
        self.assertEqual(values["Current window"], "winword.exe")
        # Erin: 60 s productive and 60 s unproductive, 90 s active and 30 s idle.
        self.assertEqual(values["Application time"], "2m 00s")
        self.assertEqual(values["Productive"], "50%")
        self.assertEqual(values["Activity"], "75%")

    def test_a_person_with_no_pc_keeps_all_labels_so_no_blank_value_is_ambiguous(self):
        rows = EmployeesTable(self.html()).body
        ed = next(row for row in rows if row[0][1] == "Ed Four")

        self.assert_every_cell_is_labelled([ed])
        self.assertEqual(ed[1][1], "Not installed")
        self.assertEqual(ed[3][1], "never")

    def test_the_30_second_refresh_returns_the_labels_too(self):
        self.add_every_pc_state()
        table = EmployeesTable(self.html(refresh=True))

        self.assertEqual(len(table.body), 4)
        self.assert_every_cell_is_labelled(table.body)

    def test_a_filtered_view_keeps_the_labels(self):
        table = EmployeesTable(self.html(group="inactive", refresh=True))

        self.assertTrue(table.body)
        self.assert_every_cell_is_labelled(table.body)

    def test_the_empty_message_is_one_full_width_cell_with_no_label(self):
        admin = make_user("admin@empty.test", Role.ADMIN, make_org("Empty Org"))
        for html in (self.html(admin), self.html(group="active")):
            rows = EmployeesTable(html).body
            self.assertEqual(len(rows), 1)
            (attrs, _), = rows[0]
            self.assertEqual(attrs.get("colspan"), "7")
            self.assertNotIn("data-label", attrs)


class NarrowBoxStyleTests(LayoutTestCase):
    def test_last_seen_may_wrap_so_a_long_date_does_not_widen_the_table(self):
        # Kept on one line, "28 May, 20:00" and a long program name made the table 3 px wider than its box.
        css = without_comments(self.html())
        self.assertIn("white-space: normal", declarations(css, ".live-table td:nth-child(4)"))

    def test_the_table_has_no_fixed_minimum_width_that_forces_sideways_scrolling(self):
        css = without_comments(self.html())
        self.assertNotIn("min-width", declarations(css, ".live-table"))

    def test_the_box_is_the_container_the_narrow_layout_measures(self):
        # Without this the @container rules never apply and the table stays wide on every screen.
        css = without_comments(self.html())
        self.assertIn("container-type: inline-size", declarations(css, ".emp-scroll"))

    def test_the_691_px_box_of_a_768_px_screen_gets_the_stacked_layout(self):
        blocks = narrow_box_blocks(without_comments(self.html()))
        self.assertEqual(len(blocks), 1)
        self.assertGreaterEqual(blocks[0][0], 691)

    def test_stacked_rows_show_their_labels_where_the_headings_are_hidden(self):
        (_, rules), = narrow_box_blocks(without_comments(self.html()))

        self.assertIn("display: none", declarations(rules, ".live-table thead"))
        self.assertIn("display: block", declarations(rules, ".live-table td"))
        self.assertIn("content: attr(data-label)", declarations(rules, ".live-table td[data-label]::before"))
        self.assertIn("white-space: normal", declarations(rules, ".live-table td"))

    def test_the_name_is_not_pinned_over_values_in_stacked_rows(self):
        (_, rules), = narrow_box_blocks(without_comments(self.html()))
        self.assertIn("position: static", declarations(rules, ".live-table td.live-name"))

    def test_the_employees_card_uses_no_inline_style(self):
        html = self.html()
        start = html.index('id="employee-monitoring"')
        self.assertNotIn("style=", html[start:html.index("</section>", start)])


class AcceptanceFailureTests(LayoutTestCase):
    def empty_row(self, **query):
        html = self.html(**query)
        return re.search(r'<td colspan="7"[^>]*>(.*?)</td>', html, re.S).group(1)

    def test_an_empty_group_does_not_claim_there_are_no_employees(self):
        # Nobody has a PC here, so no one is being monitored or paused.
        for group in ("active", "paused"):
            with self.subTest(group=group):
                row = self.empty_row(group=group)
                self.assertIn("No employees are in this group right now.", row)
                # The link back is in the "Showing" line above; a second one would repeat it.
                self.assertNotIn("Show all employees", row)
                self.assertEqual(self.html(group=group).count("Show all employees"), 1)
                self.assertNotIn("No employees yet", row)
                self.assertNotIn("Add an employee", row)

    def test_an_organization_with_no_employees_still_says_so_even_with_an_unknown_group(self):
        admin = make_user("admin@empty.test", Role.ADMIN, make_org("Empty Org"))
        row = self.empty_row(user=admin, group="not-a-group")
        self.assertIn("No employees yet.", row)

    def test_the_program_name_is_shown_in_full(self):
        device = make_device(self.e1)
        device.last_seen_at = timezone.now()
        device.focus_app = "ApplicationFrameHost.exe"
        device.save()
        self.assertIn('<span class="live-window">ApplicationFrameHost.exe</span>', self.html())

    def test_focus_scrolls_clear_of_the_sticky_top_bar(self):
        # The bar is 60 px high; a smaller padding would still hide part of a focused link.
        css = without_comments(self.html())
        margin = re.search(r"scroll-margin-top: (\d+)px", declarations(css, ".live-table .live-name a"))
        self.assertIsNotNone(margin)
        self.assertGreaterEqual(int(margin.group(1)), 60)
        # A page-wide padding made the page jump when focus entered the top bar or the sidebar.
        self.assertNotIn("scroll-padding", css)


class SingleStatusColumnTests(LayoutTestCase):
    """UX-72: one Status column, one set of words, instead of Monitoring beside Agent."""

    def rows_by_name(self, **query):
        return {row[0][1]: row for row in EmployeesTable(self.html(**query)).body}

    def test_there_is_one_status_column_and_no_agent_column(self):
        headers = EmployeesTable(self.html()).headers
        self.assertEqual(headers.count("Status"), 1)
        self.assertNotIn("Agent", headers)
        self.assertNotIn("Monitoring", headers)

    def test_a_person_who_has_not_activated_reads_not_activated_not_not_connected(self):
        from accounts.models import Membership, MembershipStatus

        Membership.objects.update_or_create(
            user=self.e4,
            defaults={"organization": self.org_a, "status": MembershipStatus.PENDING, "role": Role.EMPLOYEE},
        )
        status = self.rows_by_name()["Ed Four"][1][1]
        self.assertEqual(status, "Pending activation")
        self.assertNotIn("Not connected", self.html())

    def test_a_connected_pc_never_reads_installed_and_pending_approval_in_two_columns(self):
        self.add_every_pc_state()
        html = self.html()
        self.assertNotIn("Pending approval", html)
        self.assertNotIn(">Online<", html)

    def test_another_organizations_pending_invite_does_not_change_my_rows(self):
        from accounts.models import Membership, MembershipStatus

        other = make_org("Other Org")
        Membership.objects.update_or_create(
            user=self.e4,
            defaults={"organization": other, "status": MembershipStatus.PENDING, "role": Role.EMPLOYEE},
        )
        self.assertEqual(self.rows_by_name()["Ed Four"][1][1], "Not installed")

    def test_an_invited_person_is_stored_inactive_but_still_reads_pending_activation(self):
        # People checks the invitation first: an invited person has is_active False until they activate.
        from accounts.models import Membership, MembershipStatus

        Membership.objects.update_or_create(
            user=self.e4,
            defaults={"organization": self.org_a, "status": MembershipStatus.PENDING, "role": Role.EMPLOYEE},
        )
        self.e4.is_active = False
        self.e4.save()
        self.assertEqual(self.rows_by_name()["Ed Four"][1][1], "Pending activation")
