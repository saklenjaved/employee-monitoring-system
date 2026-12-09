"""A23: "Invitation pending" and "Activated, never signed in" are two separate Needs attention rows.

Acceptance: "Invitation pending" counts employees whose invitation is not activated (inactive account, pending
membership). "Activated, never signed in" counts active employees who never signed in. Each row's link opens a
People list with exactly the people the row counts. Expected values are worked out by hand.
"""
import re

from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.services import open_invitation
from devices.tests.test_error_pc_list_attacks import Base


class InvitationRowTests(Base):
    def setUp(self):
        self.invite("Ina Invited")
        self.invite("Ivo Invited")
        self.invite("Mia Managerinvited", Role.MANAGER)  # invited, but not an Employee
        self.invite("Olly Other", organization=self.org_b, actor=self.admin_b)
        self.person("Nina Never")  # activated, never signed in
        gone = self.person("Gus Gone")  # deactivated, never signed in: in neither row
        User.objects.filter(pk=gone.pk).update(is_active=False)
        User.objects.filter(pk=self.person("Sam Signedin").pk).update(last_login=timezone.now())

    def invite(self, name, role=Role.EMPLOYEE, organization=None, actor=None):
        organization = organization or self.org_a
        slug = name.lower().replace(" ", ".")
        user, _, _ = open_invitation(actor or self.admin_a, organization, f"{slug}@{organization.pk}.test", name, role)
        return user

    def page(self):
        return self.dashboard().content.decode()

    def row(self, link_id):
        """(text, href) of the row with this link id, or None."""
        found = re.search(r'<li[^>]*><span>([^<]*)</span><a id="%s"[^>]*href="([^"]+)"' % link_id, self.page())
        return found.groups() if found else None

    def listed(self, href):
        self.client.force_login(self.admin_a)
        response = self.client.get(href)
        self.assertEqual(response.status_code, 200)
        return sorted(person.full_name for person in response.context["listing"]["page"])

    def test_invitation_pending_counts_only_inactive_invited_employees_of_this_organization(self):
        text, _ = self.row("attn-go-invited")
        self.assertTrue(text.startswith("2 employees invited"), text)

    def test_activated_never_signed_in_is_a_separate_row_and_leaves_out_invited_people(self):
        text, _ = self.row("attn-go-not-signed-in")
        self.assertTrue(text.startswith("1 employee activated"), text)
        self.assertNotIn("invitation pending", text)

    def test_the_pending_link_lists_exactly_the_people_it_counts(self):
        _, href = self.row("attn-go-invited")
        self.assertEqual(self.listed(href), ["Ina Invited", "Ivo Invited"])

    def test_the_never_signed_in_link_lists_exactly_the_people_it_counts(self):
        _, href = self.row("attn-go-not-signed-in")
        self.assertEqual(self.listed(href), ["Nina Never"])

    def test_the_pending_list_shows_the_status_pending_activation_not_active(self):
        _, href = self.row("attn-go-invited")
        self.client.force_login(self.admin_a)
        page = self.client.get(href).content.decode()
        self.assertIn("Pending activation", page)

    def test_activating_an_invitation_moves_the_person_between_the_rows(self):
        User.objects.filter(full_name="Ina Invited").update(is_active=True)
        from accounts.models import Membership, MembershipStatus

        Membership.objects.filter(user__full_name="Ina Invited").update(status=MembershipStatus.ACTIVE)
        self.assertTrue(self.row("attn-go-invited")[0].startswith("1 employee invited"))
        self.assertTrue(self.row("attn-go-not-signed-in")[0].startswith("2 employees activated"))

    def test_the_rows_vanish_when_nobody_is_invited_or_unsigned(self):
        User.objects.exclude(pk__in=[self.admin_a.pk, self.admin_b.pk]).update(last_login=timezone.now())
        from accounts.models import Membership, MembershipStatus

        Membership.objects.filter(organization=self.org_a, status=MembershipStatus.PENDING).update(
            status=MembershipStatus.ENDED, end_reason="removed"
        )
        page = self.page()
        self.assertNotIn("attn-go-invited", page)
        self.assertNotIn("attn-go-not-signed-in", page)

    def test_the_live_refresh_shows_the_same_two_rows(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard_live"), HTTP_HX_REQUEST="true")
        body = response.content.decode()
        self.assertIn('id="attn-go-invited"', body)
        self.assertIn('id="attn-go-not-signed-in"', body)

    def test_each_row_counts_toward_attention_once(self):
        self.client.force_login(self.admin_a)
        live = self.client.get(reverse("dashboard_organization")).context["live"]
        self.assertEqual((live["invited_count"], live["not_signed_in_count"]), (2, 1))
