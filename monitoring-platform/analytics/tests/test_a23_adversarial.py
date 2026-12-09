"""A23 attacks: "Invitation pending" and "Activated, never signed in" on the Admin Needs attention list.

Written from the ticket: "Invitation pending" counts invited, not-yet-activated employees (inactive account,
pending membership). "Activated, never signed in" is a separate row. Each row's link opens a People list with
the same people the row counts. Expected values are worked out by hand.
"""
import re

from django.urls import reverse
from django.utils import timezone

from accounts.models import Membership, MembershipStatus, Role, User
from accounts.tests.factories import make_super_admin
from accounts.transfers import start_transfer
from devices.tests.test_error_pc_list_attacks import Base
from workforce.lifecycle import complete_transfer, remove_person
from accounts.services import open_invitation
from django.test import RequestFactory


class A23Base(Base):
    def invite(self, name, role=Role.EMPLOYEE, organization=None, actor=None):
        organization = organization or self.org_a
        slug = name.lower().replace(" ", ".")
        user, _, _ = open_invitation(actor or self.admin_a, organization, f"{slug}@{organization.pk}.test", name, role)
        return user

    def row(self, link_id, user=None, live=False):
        """(text, href) of the Needs attention row with this link id, or None."""
        self.client.force_login(user or self.admin_a)
        if live:
            response = self.client.get(reverse("dashboard_live"), HTTP_HX_REQUEST="true")
        else:
            response = self.client.get(reverse("dashboard_organization"))
        found = re.search(r'<li[^>]*><span>([^<]*)</span><a id="%s"[^>]*href="([^"]+)"' % link_id, response.content.decode())
        return found.groups() if found else None

    def listed(self, href, user=None):
        self.client.force_login(user or self.admin_a)
        response = self.client.get(href)
        self.assertEqual(response.status_code, 200)
        return sorted(p.full_name for p in response.context["listing"]["rows"])


class TenantAndRoleTests(A23Base):
    def setUp(self):
        self.invite("Ann Alpha")
        self.invite("Bea Beta", organization=self.org_b, actor=self.admin_b)
        self.invite("Bo Beta", organization=self.org_b, actor=self.admin_b)
        self.person("Nell Neverb", organization=self.org_b)

    def test_each_admin_counts_and_lists_only_their_own_organization(self):
        text_a, href_a = self.row("attn-go-invited", self.admin_a)
        text_b, href_b = self.row("attn-go-invited", self.admin_b)
        self.assertTrue(text_a.startswith("1 employee invited"), text_a)
        self.assertTrue(text_b.startswith("2 employees invited"), text_b)
        self.assertEqual(self.listed(href_a, self.admin_a), ["Ann Alpha"])
        self.assertEqual(self.listed(href_b, self.admin_b), ["Bea Beta", "Bo Beta"])

    def test_other_organizations_never_signed_in_person_is_not_counted_for_a(self):
        self.assertIsNone(self.row("attn-go-not-signed-in", self.admin_a))
        text_b, _ = self.row("attn-go-not-signed-in", self.admin_b)
        self.assertTrue(text_b.startswith("1 employee activated"), text_b)

    def test_organization_id_in_the_query_is_ignored_by_the_people_list(self):
        names = self.listed(reverse("person_list") + f"?sign_in=pending&organization_id={self.org_b.pk}&organization={self.org_b.pk}")
        self.assertEqual(names, ["Ann Alpha"])

    def test_organization_id_in_the_query_is_ignored_by_the_dashboard(self):
        self.client.force_login(self.admin_a)
        live = self.client.get(reverse("dashboard_organization"), {"organization_id": self.org_b.pk}).context["live"]
        self.assertEqual((live["invited_count"], live["not_signed_in_count"]), (1, 0))

    def test_manager_employee_and_anonymous_cannot_open_the_pending_list(self):
        manager = self.person("Mel Manager", Role.MANAGER)
        staff = self.person("Eve Staff")
        for user in (manager, staff, make_super_admin()):
            self.client.force_login(user)
            response = self.client.get(reverse("person_list"), {"sign_in": "pending"})
            self.assertIn(response.status_code, (302, 403, 404), user.role)
            self.assertNotIn("Ann Alpha", response.content.decode(), user.role)
        self.client.logout()
        response = self.client.get(reverse("person_list"), {"sign_in": "pending"})
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("Ann Alpha", response.content.decode())

    def test_manager_and_employee_cannot_read_the_live_rows(self):
        manager = self.person("Mel Manager", Role.MANAGER)
        staff = self.person("Eve Staff")
        for user in (manager, staff):
            self.client.force_login(user)
            response = self.client.get(reverse("dashboard_live"), HTTP_HX_REQUEST="true")
            self.assertNotIn("invited but not activated", response.content.decode(), user.role)
            self.assertNotIn("attn-go-invited", response.content.decode(), user.role)


class WhoIsCountedTests(A23Base):
    def test_an_invited_manager_is_in_neither_row_nor_the_pending_list(self):
        self.invite("Mia Mgr", Role.MANAGER)
        self.person("Max Mgr", Role.MANAGER)  # active manager who never signed in
        self.assertIsNone(self.row("attn-go-invited"))
        self.assertIsNone(self.row("attn-go-not-signed-in"))
        self.assertEqual(self.listed(reverse("person_list") + "?sign_in=pending"), [])
        self.assertEqual(self.listed(reverse("person_list") + "?sign_in=never"), [])

    def test_a_removed_invitation_is_not_counted(self):
        invited = self.invite("Rae Revoked")
        Membership.objects.filter(user=invited).update(status=MembershipStatus.ENDED, end_reason="removed")
        self.assertIsNone(self.row("attn-go-invited"))
        self.assertEqual(self.listed(reverse("person_list") + "?sign_in=pending"), [])

    def test_a_removed_never_signed_in_person_is_in_neither_row(self):
        gone = self.person("Rob Removed")
        remove_person(self.admin_a, gone)
        self.assertIsNone(self.row("attn-go-not-signed-in"))
        self.assertIsNone(self.row("attn-go-invited"))
        self.assertEqual(self.listed(reverse("person_list") + "?sign_in=never"), [])

    def test_a_deactivated_person_is_in_neither_row(self):
        off = self.person("Dee Deactivated")
        User.objects.filter(pk=off.pk).update(is_active=False)
        self.assertIsNone(self.row("attn-go-not-signed-in"))
        self.assertIsNone(self.row("attn-go-invited"))

    def test_a_person_who_signed_in_once_is_not_never_signed_in(self):
        user = self.person("Sid Signed")
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())
        self.assertIsNone(self.row("attn-go-not-signed-in"))

    def test_an_invited_person_with_a_login_time_is_still_pending_and_not_never(self):
        invited = self.invite("Lou Login")
        User.objects.filter(pk=invited.pk).update(last_login=timezone.now())
        self.assertTrue(self.row("attn-go-invited")[0].startswith("1 employee invited"))
        self.assertIsNone(self.row("attn-go-not-signed-in"))

    def test_a_pending_invite_on_an_active_account_is_in_exactly_one_row(self):
        # Inconsistent data (active account, pending membership) must not be counted twice.
        invited = self.invite("Dup Test")
        User.objects.filter(pk=invited.pk).update(is_active=True)
        pending = self.row("attn-go-invited")
        never = self.row("attn-go-not-signed-in")
        self.assertTrue(pending and pending[0].startswith("1 employee"))
        self.assertIsNone(never)

    def test_a_transferred_person_is_not_counted_in_the_organization_they_left(self):
        mover = self.person("Tom Transfer")
        _, code = start_transfer(make_super_admin(), mover.email, self.org_b)
        _, error = complete_transfer(RequestFactory().post("/"), mover.email, code)
        self.assertEqual(error, "")
        for admin in (self.admin_a, self.admin_b):
            for link_id in ("attn-go-invited", "attn-go-not-signed-in"):
                found = self.row(link_id, admin)
                if found:
                    _, href = found
                    # whatever a row counts, its link lists the same names
                    count = int(re.match(r"(\d+)", found[0]).group(1))
                    self.assertEqual(len(self.listed(href, admin)), count)
        self.assertIsNone(self.row("attn-go-invited", self.admin_a))
        self.assertIsNone(self.row("attn-go-not-signed-in", self.admin_a))

    def test_more_people_than_one_page_are_all_counted_and_all_listed(self):
        for number in range(30):
            self.invite(f"Pat Pending{number:02d}")
        text, href = self.row("attn-go-invited")
        self.assertTrue(text.startswith("30 employees invited"), text)
        self.assertEqual(len(self.listed(href)), 30)

    def test_singular_and_plural_wording(self):
        self.invite("One Only")
        self.assertTrue(self.row("attn-go-invited")[0].startswith("1 employee invited"))
        self.invite("Two Only")
        self.assertTrue(self.row("attn-go-invited")[0].startswith("2 employees invited"))
        self.person("Solo Never")
        self.assertIn("1 employee activated the account but has never signed in", self.row("attn-go-not-signed-in")[0])
        self.person("Duo Never")
        self.assertIn("2 employees activated their accounts but have never signed in", self.row("attn-go-not-signed-in")[0])


class LinkAndFilterTests(A23Base):
    def setUp(self):
        self.invite("Ina Invited")
        self.person("Nina Never")
        self.person("Sam Signed")
        User.objects.filter(full_name="Sam Signed").update(last_login=timezone.now())

    def everyone(self):
        return self.listed(reverse("person_list"))

    def test_the_two_links_use_different_filter_values(self):
        _, pending = self.row("attn-go-invited")
        _, never = self.row("attn-go-not-signed-in")
        self.assertIn("sign_in=pending", pending)
        self.assertIn("sign_in=never", never)
        self.assertNotEqual(pending, never)

    def test_the_two_lists_do_not_overlap(self):
        pending = self.listed(reverse("person_list") + "?sign_in=pending")
        never = self.listed(reverse("person_list") + "?sign_in=never")
        self.assertEqual(pending, ["Ina Invited"])
        self.assertEqual(never, ["Nina Never"])

    def test_unknown_or_abusive_sign_in_values_filter_nothing(self):
        everyone = self.everyone()
        self.assertEqual(len(everyone), 3)
        for value in ("PENDING", " pending", "pending ", "pending,never", "'; DROP TABLE accounts_user;--", "<script>", "%00", "😀", "x" * 5000, "all", "0"):
            self.assertEqual(self.listed_with(value), everyone, repr(value[:20]))

    def listed_with(self, value):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("person_list"), {"sign_in": value})
        self.assertEqual(response.status_code, 200)
        return sorted(p.full_name for p in response.context["listing"]["rows"])

    def test_empty_sign_in_value_filters_nothing(self):
        self.assertEqual(self.listed_with(""), self.everyone())

    def test_a_repeated_sign_in_parameter_uses_one_valid_value_and_never_widens(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("person_list") + "?sign_in=pending&sign_in=never")
        names = sorted(p.full_name for p in response.context["listing"]["rows"])
        self.assertIn(names, (["Ina Invited"], ["Nina Never"]))

    def test_pending_filter_combined_with_status_active_is_empty(self):
        self.assertEqual(self.listed(reverse("person_list") + "?sign_in=pending&status=active"), [])

    def test_pending_filter_combined_with_status_pending_keeps_the_invited_person(self):
        self.assertEqual(self.listed(reverse("person_list") + "?sign_in=pending&status=pending"), ["Ina Invited"])

    def test_never_filter_combined_with_status_pending_is_empty(self):
        self.assertEqual(self.listed(reverse("person_list") + "?sign_in=never&status=pending"), [])

    def test_the_filter_offers_both_choices_with_the_ticket_labels(self):
        self.client.force_login(self.admin_a)
        filters = self.client.get(reverse("person_list")).context["listing"]["filters"]
        sign_in = next(f for f in filters if f["name"] == "sign_in")
        self.assertEqual(
            sign_in["choices"], [("pending", "Invitation pending"), ("never", "Activated, never signed in")]
        )

    def test_the_old_label_is_not_used_for_the_never_signed_in_row(self):
        text, _ = self.row("attn-go-not-signed-in")
        self.assertNotIn("invitation pending", text.lower())


class LiveRefreshTests(A23Base):
    def test_live_partial_row_text_and_link_equal_the_full_page(self):
        self.invite("Ina Invited")
        self.invite("Ivo Invited")
        self.person("Nina Never")
        for link_id in ("attn-go-invited", "attn-go-not-signed-in"):
            self.assertEqual(self.row(link_id, live=True), self.row(link_id), link_id)

    def test_live_refresh_follows_a_new_invitation_and_a_removal(self):
        self.assertIsNone(self.row("attn-go-invited", live=True))
        invited = self.invite("Late Invite")
        self.assertTrue(self.row("attn-go-invited", live=True)[0].startswith("1 employee invited"))
        Membership.objects.filter(user=invited).update(status=MembershipStatus.ENDED, end_reason="removed")
        self.assertIsNone(self.row("attn-go-invited", live=True))

    def test_live_refresh_is_scoped_to_the_viewers_organization(self):
        self.invite("Org B Invite", organization=self.org_b, actor=self.admin_b)
        self.assertIsNone(self.row("attn-go-invited", self.admin_a, live=True))
        self.assertIsNotNone(self.row("attn-go-invited", self.admin_b, live=True))

    def test_only_invited_people_is_enough_to_count_one_attention_row(self):
        self.invite("Only Invited")
        self.client.force_login(self.admin_a)
        live = self.client.get(reverse("dashboard_organization")).context["live"]
        self.assertEqual(live["invited_count"], 1)
        self.assertEqual(live["not_signed_in_count"], 0)
        self.assertGreaterEqual(live["attention_count"], 1)

    def test_invited_and_never_signed_in_count_as_separate_rows(self):
        self.client.force_login(self.admin_a)
        before = self.client.get(reverse("dashboard_organization")).context["live"]["attention_count"]
        self.invite("Row One")
        mid = self.client.get(reverse("dashboard_organization")).context["live"]["attention_count"]
        self.person("Row Two")
        after = self.client.get(reverse("dashboard_organization")).context["live"]["attention_count"]
        # Invited adds one row. The active person adds two: never signed in, and no connected PC.
        self.assertEqual((mid - before, after - mid), (1, 2))

    def test_activating_the_invitation_moves_the_person_to_the_never_signed_in_row(self):
        invited = self.invite("Mover Invited")
        User.objects.filter(pk=invited.pk).update(is_active=True)
        Membership.objects.filter(user=invited).update(status=MembershipStatus.ACTIVE)
        self.assertIsNone(self.row("attn-go-invited", live=True))
        self.assertTrue(self.row("attn-go-not-signed-in", live=True)[0].startswith("1 employee activated"))
