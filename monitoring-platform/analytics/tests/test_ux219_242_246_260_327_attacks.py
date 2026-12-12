"""UX-219, UX-242, UX-260, UX-327: the Admin dashboard "Needs attention" rows, their order and their link names,
and the People list filter "No PC set up".

Written from the tickets, not from the code:
- UX-219: one problem is one row. An active person whose PC is only offline is counted under "Device offline",
  not also under "no PC set up". "No PC set up" counts only active employees with no active PC. A revoked PC is no PC.
- UX-242: every `bad` row comes before every plain or `info` row.
- UX-260 / UX-327: each link has its own descriptive text; "Show PCs" and "Show people" alone are gone.
Expected numbers are worked out by hand.
"""
import html
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from devices.models import MonitoringStart
from devices.tests.test_error_pc_list_attacks import pc
from devices.tests.test_ready_to_start_attacks import ready, start

from .test_ux58_attention_rows import World
from analytics.tests.helpers import with_fresh_totals

HOUR = timedelta(hours=1)
NO_PC_TEXT = re.compile(r"(\d+) active (?:person|people) with no PC set up\.")


def attention_items(page_html):
    """[(css class, text, link id, link text, href)] for each Needs attention row, in page order."""
    block = re.search(r'<ul class="attn-list">(.*?)</ul>', page_html, re.S)
    if not block:
        return []
    found = re.findall(
        r'<li(?: class="([^"]*)")?><span>([^<]*)</span><a id="([^"]+)" class="go" href="([^"]+)">([^<]+)</a></li>',
        block.group(1),
    )
    return [(css, html.unescape(text), link_id, label, html.unescape(href)) for css, text, link_id, href, label in found]


class Base(TestCase):
    def setUp(self):
        self.world = World("Alpha")

    def page(self, world=None):
        world = world or self.world
        self.client.force_login(world.admin)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(response.status_code, 200)
        return response

    def live(self, world=None):
        world = world or self.world
        self.client.force_login(world.admin)
        return self.client.get(reverse("dashboard_live"))

    def no_pc_count(self, response):
        found = NO_PC_TEXT.search(response.content.decode())
        return int(found.group(1)) if found else 0


@with_fresh_totals
class NoOverlapTests(Base):
    def test_an_active_person_with_an_offline_pc_is_counted_only_under_offline(self):
        ready(self.world.person(), "OFF-PC", seen_ago=HOUR)
        response = self.page()
        live = response.context["live"]
        self.assertEqual(live["to_connect_count"], 0)
        self.assertEqual(self.no_pc_count(response), 0)
        self.assertContains(response, "1 device with status Device offline.")
        self.assertEqual(live["attention_count"], 1)  # one problem, one row

    def test_the_offline_pc_does_not_open_a_no_pc_link(self):
        ready(self.world.person(), "OFF-PC", seen_ago=HOUR)
        self.assertNotContains(self.page(), "attn-go-not-connected")

    def test_a_pc_that_never_checked_in_is_a_pc_not_a_missing_one(self):
        ready(self.world.person(), "NEVER", seen_ago=None)
        response = self.page()
        self.assertEqual(response.context["live"]["to_connect_count"], 0)
        self.assertContains(response, "1 device with status Device offline.")

    def test_an_active_person_with_no_pc_is_counted_only_under_no_pc(self):
        self.world.person()
        response = self.page()
        self.assertEqual(response.context["live"]["to_connect_count"], 1)
        self.assertContains(response, "1 active person with no PC set up.")
        self.assertNotContains(response, "Device offline")
        self.assertEqual(response.context["live"]["attention_count"], 1)

    def test_a_person_whose_only_pc_was_revoked_counts_as_having_none(self):
        ready(self.world.person(), "REVOKED", active=False)
        response = self.page()
        self.assertEqual(response.context["live"]["to_connect_count"], 1)
        self.assertNotContains(response, "Device offline")  # a revoked PC is not an offline PC either

    def test_a_revoked_pc_beside_an_offline_one_still_counts_as_a_person_with_a_pc(self):
        person = self.world.person()
        ready(person, "REVOKED", active=False)
        ready(person, "OFF", seen_ago=HOUR)
        response = self.page()
        self.assertEqual(response.context["live"]["to_connect_count"], 0)
        self.assertContains(response, "1 device with status Device offline.")

    def test_an_online_person_is_in_neither_row(self):
        self.world.monitored()
        response = self.page()
        self.assertEqual(response.context["live"]["to_connect_count"], 0)
        self.assertEqual(response.context["live"]["attention_count"], 0)

    def test_an_inactive_person_without_a_pc_is_not_counted(self):
        person = self.world.person()
        User.objects.filter(pk=person.pk).update(is_active=False)
        self.assertEqual(self.page().context["live"]["to_connect_count"], 0)

    def test_an_admin_or_manager_without_a_pc_is_not_counted_as_a_person_to_connect(self):
        self.world.person(role=Role.MANAGER)
        # the world's Admin has no PC either
        self.assertEqual(self.page().context["live"]["to_connect_count"], 0)

    def test_two_people_with_no_pc_use_the_plural(self):
        self.world.person()
        self.world.person()
        self.assertContains(self.page(), "2 active people with no PC set up.")

    def test_a_mix_counts_each_person_in_exactly_one_row(self):
        # 3 without a PC, 2 offline, 1 online, 1 with a revoked PC only (counts as none): no PC = 4, offline = 2.
        self.world.without_pc(3)
        self.world.offline_employees(2)
        self.world.monitored()
        ready(self.world.person(), "REV", active=False)
        response = self.page()
        self.assertEqual(response.context["live"]["to_connect_count"], 4)
        self.assertContains(response, "4 active people with no PC set up.")
        self.assertContains(response, "2 devices with status Device offline.")
        self.assertEqual(response.context["live"]["attention_count"], 2)

    def test_another_organizations_people_and_pcs_never_change_the_count(self):
        other = World("Bravo")
        other.without_pc(5)
        other.offline_employees(3)
        self.world.monitored()
        response = self.page()
        self.assertEqual(response.context["live"]["to_connect_count"], 0)
        self.assertEqual(response.context["live"]["attention_count"], 0)

    def test_another_organizations_pc_does_not_make_my_person_look_connected(self):
        mine = self.world.person()
        other = World("Bravo")
        # Same user id cannot be shared, but a PC row of the other organization naming my person must not count.
        pc(mine, "STRAY", error="", organization=other.org)
        self.assertEqual(self.page().context["live"]["to_connect_count"], 1)

    def test_the_live_refresh_agrees_with_the_page(self):
        self.world.without_pc(2)
        self.world.offline_employees(1)
        live = self.live().content.decode()
        self.assertIn("2 active people with no PC set up.", live)
        self.assertIn("1 device with status Device offline.", live)


class PeopleListNoPcFilterTests(Base):
    def names(self, user=None, **params):
        self.client.force_login(user or self.world.admin)
        response = self.client.get(reverse("person_list"), params)
        self.assertEqual(response.status_code, 200)
        return sorted(p.full_name for p in response.context["listing"]["page"])

    def test_no_pc_lists_exactly_the_active_employees_with_no_active_pc(self):
        nobody = self.world.person()
        revoked = self.world.person()
        ready(revoked, "REV", active=False)
        offline = self.world.person()
        ready(offline, "OFF", seen_ago=HOUR)
        online = self.world.person()
        ready(online, "ON")
        inactive = self.world.person()
        User.objects.filter(pk=inactive.pk).update(is_active=False)
        manager = self.world.person(role=Role.MANAGER)
        expected = sorted([nobody.full_name, revoked.full_name])
        self.assertEqual(self.names(connection="no_pc"), expected)
        self.assertNotIn(manager.full_name, self.names(connection="no_pc"))

    def test_the_list_and_the_dashboard_count_are_the_same_people(self):
        self.world.without_pc(3)
        self.world.offline_employees(2)
        ready(self.world.person(), "ON")
        listed = len(self.names(connection="no_pc"))
        self.assertEqual(listed, self.page().context["live"]["to_connect_count"])
        self.assertEqual(listed, 3)

    def test_the_dashboard_link_opens_that_filter(self):
        self.world.without_pc(1)
        rows = {row[2]: row for row in attention_items(self.page().content.decode())}
        href = rows["attn-go-not-connected"][4]
        self.assertEqual(href, reverse("person_list") + "?connection=no_pc")
        self.client.force_login(self.world.admin)
        self.assertEqual(len(self.client.get(href).context["listing"]["page"]), 1)

    def test_not_connected_still_lists_the_offline_person_too(self):
        nobody = self.world.person()
        offline = self.world.person()
        ready(offline, "OFF", seen_ago=HOUR)
        ready(self.world.person(), "ON")
        self.assertEqual(
            self.names(connection="not_connected"), sorted([nobody.full_name, offline.full_name])
        )

    def test_the_filter_never_lists_another_organizations_people(self):
        mine = self.world.person()
        other = World("Bravo")
        theirs = other.person()
        self.assertEqual(self.names(connection="no_pc"), [mine.full_name])
        self.assertEqual(self.names(user=other.admin, connection="no_pc"), [theirs.full_name])

    def test_an_organization_id_in_the_query_is_ignored(self):
        mine = self.world.person()
        other = World("Bravo")
        other.person()
        self.assertEqual(
            self.names(connection="no_pc", organization_id=other.org.pk, organization=other.org.pk), [mine.full_name]
        )

    def test_a_pc_of_another_organization_does_not_hide_my_person(self):
        mine = self.world.person()
        other = World("Bravo")
        pc(mine, "STRAY", error="", organization=other.org)
        self.assertEqual(self.names(connection="no_pc"), [mine.full_name])

    def test_an_employee_cannot_open_the_people_list_with_the_filter(self):
        employee = self.world.person()
        self.client.force_login(employee)
        response = self.client.get(reverse("person_list"), {"connection": "no_pc"})
        self.assertIn(response.status_code, (302, 403, 404))

    def test_the_filter_option_is_offered_with_its_name(self):
        self.client.force_login(self.world.admin)
        self.assertContains(self.client.get(reverse("person_list")), "No PC set up")

    def test_an_unknown_connection_value_is_not_treated_as_no_pc(self):
        self.world.person()
        ready(self.world.person(), "ON")
        # An unknown value must not crash and must not silently list the no-PC people as if it were that filter.
        self.client.force_login(self.world.admin)
        response = self.client.get(reverse("person_list"), {"connection": "bogus"})
        self.assertEqual(response.status_code, 200)
        # Two employees, unfiltered. The no-PC filter would give one.
        self.assertEqual(len(response.context["listing"]["page"]), 2)


@with_fresh_totals
class RowOrderAndLinkNameTests(Base):
    def setUp(self):
        super().setUp()
        self.world.every_row()
        # the invited row: an invitation that was not accepted yet
        invited = self.world.person(signed_in=False)
        from accounts.models import Membership, MembershipStatus

        Membership.objects.filter(user=invited).update(status=MembershipStatus.PENDING)
        User.objects.filter(pk=invited.pk).update(is_active=False)
        self.items = attention_items(self.page().content.decode())

    def test_every_row_shows(self):
        ids = [item[2] for item in self.items]
        for wanted in (
            "attn-go-monitoring-off", "attn-go-pending", "attn-go-timed-out", "attn-go-ready",
            "attn-go-not-signed-in", "attn-go-not-connected", "attn-go-offline", "attn-go-errors", "attn-go-unclassified",
        ):
            self.assertIn(wanted, ids)

    def test_every_bad_row_comes_before_every_plain_or_info_row(self):
        classes = [item[0] for item in self.items]
        self.assertIn("bad", classes)
        last_bad = max(i for i, css in enumerate(classes) if css == "bad")
        first_other = min(i for i, css in enumerate(classes) if css != "bad")
        self.assertLess(last_bad, first_other, classes)

    def test_the_bad_rows_are_the_five_that_need_action(self):
        bad = {item[2] for item in self.items if item[0] == "bad"}
        self.assertEqual(
            bad,
            {"attn-go-monitoring-off", "attn-go-timed-out", "attn-go-not-connected", "attn-go-offline", "attn-go-errors"},
        )

    def test_the_info_row_is_last(self):
        self.assertEqual(self.items[-1][2], "attn-go-unclassified")
        self.assertEqual(self.items[-1][0], "info")

    def test_the_live_refresh_has_the_same_order(self):
        live_items = attention_items(self.live().content.decode())
        self.assertEqual([i[2] for i in live_items], [i[2] for i in self.items])

    def test_every_link_text_is_different(self):
        labels = [item[3] for item in self.items]
        self.assertEqual(len(labels), len(set(labels)), labels)

    def test_no_link_is_the_bare_show_pcs_or_show_people(self):
        for item in self.items:
            self.assertNotIn(item[3].strip(), ("Show PCs", "Show people", "Show PC", "Show person"), item)

    def test_the_wording_of_the_ticket_examples(self):
        by_id = {item[2]: item[3] for item in self.items}
        self.assertIn("waiting for approval", by_id["attn-go-pending"].lower())
        self.assertIn("not signed in", by_id["attn-go-not-signed-in"].lower())

    def test_each_link_still_points_where_its_row_says(self):
        hrefs = {item[2]: item[4] for item in self.items}
        deployment = reverse("deployment")
        people = reverse("person_list")
        self.assertEqual(hrefs["attn-go-pending"], deployment + "?connection=pairing_pending#employees")
        self.assertEqual(hrefs["attn-go-ready"], deployment + "?connection=ready_to_start#employees")
        self.assertEqual(hrefs["attn-go-timed-out"], deployment + "?connection=start_timed_out#employees")
        self.assertEqual(hrefs["attn-go-offline"], deployment + "?connection=offline#employees")
        self.assertEqual(hrefs["attn-go-errors"], deployment + "?connection=failed#employees")
        self.assertEqual(hrefs["attn-go-not-signed-in"], people + "?sign_in=never")
        self.assertEqual(hrefs["attn-go-invited"], people + "?sign_in=pending")
        self.assertEqual(hrefs["attn-go-not-connected"], people + "?connection=no_pc")

    def test_the_invited_row_is_present_and_plain(self):
        invited = [item for item in self.items if item[2] == "attn-go-invited"]
        self.assertEqual(len(invited), 1)
        self.assertEqual(invited[0][0], "")

    def test_the_badge_counts_rows_after_the_split(self):
        # monitoring off, pending, timed out, ready, invited, not signed in, no PC, offline, errors, unclassified
        self.assertEqual(self.page().context["live"]["attention_count"], len(self.items))


class OrderWithFewRowsTests(Base):
    def test_a_bad_row_alone_and_a_plain_row_keep_bad_first(self):
        self.world.ready_pcs(1)  # plain row
        self.world.without_pc(1)  # bad row
        items = attention_items(self.page().content.decode())
        self.assertEqual([i[0] for i in items], ["bad", ""])

    def test_a_timed_out_row_sits_above_the_waiting_for_approval_row(self):
        self.world.pending_approvals(1)
        self.world.timed_out_starts(1)
        ids = [i[2] for i in attention_items(self.page().content.decode())]
        self.assertLess(ids.index("attn-go-timed-out"), ids.index("attn-go-pending"))

    def test_the_error_row_sits_above_the_ready_to_start_row(self):
        self.world.ready_pcs(1)
        self.world.error_pcs(1)
        ids = [i[2] for i in attention_items(self.page().content.decode())]
        self.assertLess(ids.index("attn-go-errors"), ids.index("attn-go-ready"))
