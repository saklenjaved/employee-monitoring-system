"""Attacks from the permission review: a corrected invitation email, mail errors in logs, odd POSTs."""
from smtplib import SMTPRecipientsRefused
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from accounts.activation import issue_code
from accounts.models import MembershipStatus, Role, User
from accounts.services import activate_membership, invite_token, invited_email, open_invitation
from audit.models import AuditLog
from organizations.models import Organization
from organizations.services import update_organization_admin

PASSWORD = "a-long-test-password-1"


class ReviewAttackTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org = Organization.objects.create(name="Org")
        self.super_admin = User.objects.create_superuser(email="s@p.test", password=PASSWORD, full_name="S")
        self.client.force_login(self.super_admin)

    def invite(self, email="wrong@x.test"):
        return open_invitation(self.super_admin, self.org, email, "New Admin", Role.ADMIN)

    def test_code_and_link_sent_to_a_mistyped_address_stop_working_when_it_is_corrected(self):
        user, membership, code = self.invite()
        old_link = invite_token(user)
        update_organization_admin(self.super_admin, user, "right@x.test", "New Admin")
        self.assertEqual(invited_email(old_link), "")
        activated, error = activate_membership(mock.Mock(META={}), "right@x.test", code, PASSWORD)
        self.assertIsNone(activated)
        self.assertTrue(error)
        membership.refresh_from_db()
        self.assertEqual(membership.status, MembershipStatus.PENDING)

    def test_a_name_change_keeps_the_pending_code(self):
        user, membership, code = self.invite()
        link = invite_token(user)
        update_organization_admin(self.super_admin, user, user.email, "Other Name")
        self.assertEqual(invited_email(link), "wrong@x.test")
        activated, _ = activate_membership(mock.Mock(META={}), "wrong@x.test", code, PASSWORD)
        self.assertEqual(activated.pk, user.pk)

    def test_the_super_admin_is_told_to_resend_and_the_page_says_there_is_no_code(self):
        user, _, _ = self.invite()
        response = self.client.post(
            reverse("organization_admin_edit", args=[user.pk]), {"email": "right@x.test", "full_name": "N"}, follow=True
        )
        self.assertContains(response, "Resend invitation to email a new one")
        self.assertContains(response, "no working code, resend it")

    def test_a_refused_invitation_address_is_not_written_to_the_log(self):
        refused = SMTPRecipientsRefused({"private@x.test": (550, b"no")})
        with mock.patch("accounts.services.send_mail", side_effect=refused):
            with self.assertLogs("accounts.services", level="ERROR") as logs:
                self.client.post(
                    reverse("organization_admin_create", args=[self.org.pk]),
                    {"email": "private@x.test", "full_name": "P"},
                )
        self.assertNotIn("private@x.test", "\n".join(logs.output))

    def test_a_second_submit_that_hits_the_database_is_a_form_error(self):
        for url, data in (
            (reverse("organization_admin_create", args=[self.org.pk]), {}),
            (reverse("admin_new"), {"organization": self.org.pk}),
        ):
            with mock.patch("organizations.views.create_organization_admin", side_effect=IntegrityError):
                response = self.client.post(url, {"email": "a@x.test", "full_name": "A", **data})
            self.assertContains(response, "already exists in this organization")

    def test_a_post_without_a_clear_choice_changes_nothing_and_sends_nothing(self):
        user, _, _ = self.invite()
        for url in (
            reverse("organization_set_active", args=[self.org.pk]),
            reverse("organization_admin_set_active", args=[user.pk]),
        ):
            for data in ({}, {"active": ""}, {"active": "false"}):
                self.assertEqual(self.client.post(url, data).status_code, 400)
        self.org.refresh_from_db()
        self.assertTrue(self.org.is_active)
        self.assertEqual(len(mail.outbox), 0)

class FollowUpAttackTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org = Organization.objects.create(name="Northwind Analytics")
        self.super_admin = User.objects.create_superuser(email="s@p.test", password=PASSWORD, full_name="S")
        self.client.force_login(self.super_admin)

    def invite(self):
        return open_invitation(self.super_admin, self.org, "a@x.test", "A", Role.ADMIN)

    def resend(self, user):
        return self.client.post(reverse("organization_admin_resend_invite", args=[user.pk]), follow=True)

    def test_a_failed_resend_keeps_the_code_the_person_already_has(self):
        user, membership, code = self.invite()
        with mock.patch("accounts.services.send_mail", side_effect=OSError):
            with self.assertLogs("accounts.services", level="ERROR"):
                self.resend(user)
        self.assertFalse(AuditLog.objects.filter(action="membership.invite_resent").exists())
        activated, _ = activate_membership(mock.Mock(META={}), "a@x.test", code, PASSWORD)
        self.assertEqual(activated.pk, user.pk)

    def test_a_failed_first_send_leaves_no_working_code(self):
        with mock.patch("accounts.services.send_mail", side_effect=OSError):
            with self.assertLogs("accounts.services", level="ERROR"):
                response = self.client.post(
                    reverse("organization_admin_create", args=[self.org.pk]),
                    {"email": "a@x.test", "full_name": "A"},
                    follow=True,
                )
        self.assertContains(response, "no working code, resend it")
        self.assertNotContains(response, "code expires")

    def test_a_name_differing_only_in_capitals_is_refused_on_create_and_rename(self):
        data = {"name": "northwind ANALYTICS", "admin_full_name": "A", "admin_email": "a@x.test"}
        self.assertContains(self.client.post(reverse("organization_create"), data), "already exists")
        other = Organization.objects.create(name="Other")
        url = reverse("organization_edit", args=[other.pk])
        self.assertContains(self.client.post(url, {"name": "NORTHWIND analytics"}), "already exists")
        self.assertEqual(Organization.objects.count(), 2)

    def test_the_capitals_of_an_organizations_own_name_can_be_changed(self):
        self.client.post(reverse("organization_edit", args=[self.org.pk]), {"name": "NorthWind Analytics"})
        self.org.refresh_from_db()
        self.assertEqual(self.org.name, "NorthWind Analytics")

    def test_a_deactivated_organization_takes_no_new_or_repeated_invitation(self):
        user, _, _ = self.invite()
        self.org.is_active = False
        self.org.save()
        mail.outbox.clear()
        url = reverse("organization_admin_create", args=[self.org.pk])
        self.client.post(url, {"email": "b@x.test", "full_name": "B"})
        self.assertFalse(User.objects.filter(email="b@x.test").exists())
        self.resend(user)
        self.assertEqual(len(mail.outbox), 0)
        page = self.client.get(reverse("organization_detail", args=[self.org.pk]))
        self.assertNotContains(page, url)
        self.assertNotContains(page, reverse("organization_admin_resend_invite", args=[user.pk]))
        self.assertContains(page, "activate the organization to resend")
