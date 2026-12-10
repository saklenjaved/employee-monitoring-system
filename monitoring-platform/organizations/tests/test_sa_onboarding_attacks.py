"""Attacks on the Super Admin onboarding tickets SA1 to SA9, written from the intended behavior."""
import re
import smtplib
from datetime import datetime, timedelta, timezone as dt_timezone
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.core.mail.backends.base import BaseEmailBackend
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import ActivationCode, Membership, MembershipStatus, Role, User
from accounts.services import open_invitation
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.models import SummaryRun
from audit.models import AuditLog
from devices.tests.test_setup import make_device
from organizations.models import Organization

BROKEN_MAIL = "organizations.tests.test_sa_onboarding_attacks.BrokenBackend"
REFUSING_MAIL = "organizations.tests.test_sa_onboarding_attacks.RefusingBackend"


class BrokenBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        raise OSError("mail server is down")


class RefusingBackend(BaseEmailBackend):
    """What Django's SMTP backend raises when the server refuses the address."""

    def send_messages(self, email_messages):
        raise smtplib.SMTPRecipientsRefused({email_messages[0].to[0]: (550, b"no such user")})


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.root = make_super_admin("root@sa.test")
        self.org = make_org("Alpha")
        self.other = make_org("Beta")
        self.admin = make_user("admin@alpha.test", Role.ADMIN, self.org, "Alpha Admin")
        self.other_admin = make_user("admin@beta.test", Role.ADMIN, self.other, "Beta Admin")
        self.client.force_login(self.root)

    def invite(self, email, organization=None):
        user, membership, _ = open_invitation(
            self.root, organization or self.org, email, "Invited Person", Role.ADMIN
        )
        return user, membership

    def new_customer(self, **changes):
        data = {"name": "Gamma", "admin_full_name": "Gia Admin", "admin_email": "gia@gamma.test"}
        data.update(changes)
        return self.client.post(reverse("organization_create"), data)

    def assert_nothing_created(self):
        self.assertEqual(sorted(Organization.objects.values_list("name", flat=True)), ["Alpha", "Beta"])
        self.assertEqual(User.objects.count(), 3)
        self.assertFalse(AuditLog.objects.filter(action__in=["organization.created", "membership.invited"]).exists())
        self.assertEqual(mail.outbox, [])

    def messages_of(self, response):
        return " ".join(str(message) for message in response.context["messages"])


class CopyTests(Base):
    """SA1."""

    def test_every_admin_invite_page_promises_a_code_not_a_link(self):
        for url in (
            reverse("organization_admin_create", args=[self.org.pk]),
            reverse("admin_new"),
        ):
            response = self.client.get(url)
            self.assertContains(response, "8-digit activation code")
            self.assertNotContains(response, "link to choose a password")
        self.assertContains(self.client.get(reverse("organization_create")), "8-digit activation code")

    def test_the_email_really_holds_an_8_digit_code(self):
        self.new_customer()
        self.assertRegex(mail.outbox[0].body, r"(?<!\d)\d{8}(?!\d)")


class NewCustomerTests(Base):
    """SA2."""

    def test_one_submit_creates_both_sends_one_email_and_audits_both(self):
        response = self.new_customer(admin_email="  Gia@Gamma.TEST ")
        org = Organization.objects.get(name="Gamma")
        self.assertRedirects(response, reverse("organization_detail", args=[org.pk]), fetch_redirect_response=False)
        admin = User.objects.get(email="gia@gamma.test")
        self.assertEqual((admin.organization, admin.role, admin.is_active), (org, Role.ADMIN, False))
        self.assertEqual(Membership.objects.get(user=admin).status, MembershipStatus.PENDING)
        self.assertEqual([m.to for m in mail.outbox], [["gia@gamma.test"]])
        actions = AuditLog.objects.filter(organization=org, actor=self.root).values_list("action", flat=True)
        self.assertEqual(sorted(actions), ["membership.invited", "organization.created"])

    def test_form_asks_for_no_time_zone(self):
        form = self.client.get(reverse("organization_create")).context["form"]
        self.assertEqual(sorted(form.fields), ["admin_email", "admin_full_name", "name"])

    def test_database_failure_during_the_invitation_leaves_no_organization(self):
        with mock.patch("accounts.services.record_event", side_effect=RuntimeError("db down")):
            with self.assertRaises(RuntimeError):
                self.new_customer()
        self.assert_nothing_created()

    def test_super_admin_email_in_other_letter_case_creates_nothing(self):
        response = self.new_customer(admin_email=" ROOT@sa.test ")
        self.assertEqual(response.status_code, 200)
        self.assert_nothing_created()

    def test_each_missing_or_blank_field_creates_nothing(self):
        for field in ("name", "admin_full_name", "admin_email"):
            for value in ("", "   "):
                with self.subTest(field=field, value=value):
                    self.assertEqual(self.new_customer(**{field: value}).status_code, 200)
        self.assert_nothing_created()

    def test_over_long_names_create_nothing(self):
        self.assertEqual(self.new_customer(name="n" * 201).status_code, 200)
        self.assertEqual(self.new_customer(admin_full_name="n" * 201).status_code, 200)
        self.assert_nothing_created()

    def test_email_longer_than_the_database_column_is_a_form_error(self):
        # The email column holds 254 characters; PostgreSQL fails with a 500 on anything longer.
        email = "a" * 60 + "@" + ".".join(["b" * 60] * 4) + ".test"  # 309 characters
        response = self.new_customer(admin_email=email)
        self.assertEqual(response.status_code, 200)
        self.assertIn("admin_email", response.context["form"].errors)
        self.assert_nothing_created()

    @override_settings(EMAIL_BACKEND=BROKEN_MAIL)
    def test_mail_failure_keeps_both_and_does_not_claim_the_code_was_sent(self):
        with self.assertLogs("accounts.services", "ERROR"):
            response = self.new_customer()
        org = Organization.objects.get(name="Gamma")
        self.assertTrue(User.objects.filter(email="gia@gamma.test", organization=org).exists())
        text = self.messages_of(self.client.get(response.url))
        self.assertIn("could not be sent", text)
        self.assertNotIn("was emailed", text)

    def test_posting_the_same_form_twice_creates_one_customer_and_sends_one_email(self):
        self.new_customer()
        response = self.new_customer()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Organization.objects.filter(name="Gamma").count(), 1)
        self.assertEqual(User.objects.filter(email="gia@gamma.test").count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_email_used_in_another_organization_leaves_that_account_alone(self):
        self.new_customer(admin_email="admin@alpha.test")
        self.admin.refresh_from_db()
        self.assertEqual((self.admin.organization, self.admin.is_active), (self.org, True))
        self.assertEqual(User.objects.filter(email="admin@alpha.test").count(), 2)

    def test_markup_in_the_names_is_escaped_on_the_landing_page(self):
        response = self.new_customer(name="<script>x()</script>", admin_full_name="<img src=y onerror=z()>")
        page = self.client.get(response.url).content.decode()
        self.assertNotIn("<script>x()", page)
        self.assertNotIn("<img src=y", page)

    def test_other_roles_and_anonymous_cannot_create_a_customer(self):
        manager = make_user("mgr@alpha.test", Role.MANAGER, self.org)
        employee = make_user("emp@alpha.test", Role.EMPLOYEE, self.org)
        for user in (self.admin, manager, employee):
            self.client.force_login(user)
            with self.subTest(role=user.role):
                self.assertEqual(self.new_customer().status_code, 403)
        self.client.logout()
        self.assertEqual(self.new_customer().status_code, 302)
        self.assertFalse(Organization.objects.filter(name="Gamma").exists())
        self.assertEqual(mail.outbox, [])

    def test_new_pages_refuse_a_post_without_a_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.root)
        for url in (
            reverse("organization_create"),
            reverse("admin_new"),
            reverse("organization_edit", args=[self.org.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(client.post(url, {"name": "Gamma"}).status_code, 403)


class StayInContextTests(Base):
    """SA3."""

    def test_create_admin_lands_on_that_organization(self):
        response = self.client.post(
            reverse("organization_admin_create", args=[self.org.pk]),
            {"email": "n@alpha.test", "full_name": "N"},
        )
        self.assertRedirects(response, reverse("organization_detail", args=[self.org.pk]))

    def test_resend_lands_on_that_organization_not_the_admins_list(self):
        user, _ = self.invite("p@alpha.test")
        response = self.client.post(reverse("organization_admin_resend_invite", args=[user.pk]))
        self.assertRedirects(response, reverse("organization_detail", args=[self.org.pk]))

    def test_cancel_on_add_and_edit_goes_back_to_the_organization(self):
        detail = reverse("organization_detail", args=[self.org.pk])
        for url in (
            reverse("organization_admin_create", args=[self.org.pk]),
            reverse("organization_admin_edit", args=[self.admin.pk]),
            reverse("organization_edit", args=[self.org.pk]),
        ):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), f'<a href="{detail}">Cancel</a>', html=True)


class NewAdminFromListTests(Base):
    """SA4."""

    def post(self, organization, email="new@x.test", full_name="New Person"):
        return self.client.post(
            reverse("admin_new"), {"organization": organization, "email": email, "full_name": full_name}
        )

    def assert_no_invitation(self):
        self.assertEqual(User.objects.count(), 3)
        self.assertFalse(AuditLog.objects.filter(action="membership.invited").exists())
        self.assertEqual(mail.outbox, [])

    def test_admins_list_offers_new_admin(self):
        self.assertContains(self.client.get(reverse("admin_list")), f'href="{reverse("admin_new")}"')

    def test_picker_offers_only_active_organizations(self):
        Organization.objects.filter(pk=self.other.pk).update(is_active=False)
        form = self.client.get(reverse("admin_new")).context["form"]
        self.assertEqual([str(value) for value, _ in form.fields["organization"].choices], ["", str(self.org.pk)])

    def test_posting_a_deactivated_organization_creates_nothing(self):
        Organization.objects.filter(pk=self.other.pk).update(is_active=False)
        self.assertEqual(self.post(self.other.pk).status_code, 200)
        self.assert_no_invitation()

    def test_missing_unknown_or_garbage_organization_creates_nothing(self):
        for value in ("", "999999", "abc", "-1"):
            with self.subTest(value=value):
                self.assertEqual(self.post(value).status_code, 200)
        self.assert_no_invitation()

    def test_invitation_belongs_to_the_picked_organization_and_lands_there(self):
        response = self.post(self.other.pk)
        self.assertRedirects(response, reverse("organization_detail", args=[self.other.pk]))
        self.assertEqual(User.objects.get(email="new@x.test").organization, self.other)
        self.assertEqual(AuditLog.objects.get(action="membership.invited").organization, self.other)
        self.assertEqual([m.to for m in mail.outbox], [["new@x.test"]])

    def test_duplicate_in_the_picked_organization_in_other_case_is_a_form_error(self):
        response = self.post(self.org.pk, email="ADMIN@alpha.test")
        self.assertIn("email", response.context["form"].errors)
        self.assert_no_invitation()

    def test_super_admin_email_is_refused(self):
        response = self.post(self.org.pk, email="Root@sa.test")
        self.assertIn("email", response.context["form"].errors)
        self.assert_no_invitation()

    def test_other_roles_cannot_invite_into_any_organization(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.post(self.other.pk).status_code, 403)
        self.assertEqual(self.post(self.org.pk).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin_new")).status_code, 403)
        self.assert_no_invitation()


class OrganizationFilterTests(Base):
    """SA5: search, status and PC filters."""

    def setUp(self):
        super().setUp()
        now, old = timezone.now(), timezone.now() - timedelta(days=2)
        # Alpha: one online, one offline. Beta: all online. Idle Co: only a revoked PC. Closed Co: deactivated.
        make_device(make_user("e1@alpha.test", Role.EMPLOYEE, self.org), last_seen=now)
        make_device(make_user("e2@alpha.test", Role.EMPLOYEE, self.org), last_seen=old)
        make_device(make_user("e1@beta.test", Role.EMPLOYEE, self.other), last_seen=now)
        idle = make_org("Idle Co")
        revoked = make_device(make_user("e1@idle.test", Role.EMPLOYEE, idle), last_seen=old)
        revoked.is_active = False
        revoked.save()
        Organization.objects.create(name="Closed Co", is_active=False)

    def names(self, query):
        response = self.client.get(reverse("organization_list") + query)
        self.assertEqual(response.status_code, 200)
        return [org.name for org in response.context["listing"]["page"]]

    def test_offline_filter_shows_only_organizations_with_an_offline_active_pc(self):
        self.assertEqual(self.names("?pcs=offline"), ["Alpha"])

    def test_no_pc_filter_ignores_revoked_pcs(self):
        self.assertEqual(self.names("?pcs=none"), ["Closed Co", "Idle Co"])

    def test_status_filters(self):
        self.assertEqual(self.names("?status=deactivated"), ["Closed Co"])
        self.assertEqual(self.names("?status=active"), ["Alpha", "Beta", "Idle Co"])

    def test_search_combines_with_a_filter(self):
        self.assertEqual(self.names("?q=co&status=active"), ["Idle Co"])

    def test_junk_parameters_show_everything(self):
        self.assertEqual(
            self.names("?status=x&pcs=%27--&sort=enrollment_token_hash&dir=up&page=abc"),
            ["Alpha", "Beta", "Closed Co", "Idle Co"],
        )

    def test_a_search_with_no_match_does_not_say_there_are_no_organizations(self):
        response = self.client.get(reverse("organization_list") + "?q=zzz")
        self.assertContains(response, "No organizations match")
        self.assertNotContains(response, "No organizations yet")

    def test_the_pager_keeps_the_filter(self):
        for number in range(30):
            Organization.objects.create(name=f"Closed {number:02d}", is_active=False)
        response = self.client.get(reverse("organization_list") + "?status=deactivated&page=2")
        page = response.context["listing"]["page"]
        self.assertEqual(len(page), 6)  # 31 deactivated, 25 per page
        self.assertFalse(any(org.is_active for org in page))
        self.assertIn("status=deactivated", response.context["listing"]["querystring"])

    def test_tiles_link_to_the_filtered_lists_they_count(self):
        page = self.client.get(reverse("dashboard"), follow=True)
        base = reverse("organization_list")
        self.assertContains(page, f'href="{base}?status=active"')
        self.assertContains(page, f'href="{base}?pcs=offline"')

    def test_filtered_list_is_super_admin_only(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("organization_list") + "?q=Beta")
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(b"Beta", response.content)


class PlatformWarningTests(Base):
    """SA5: totals out of date and Needs attention."""

    def dashboard(self):
        return self.client.get(reverse("dashboard"), follow=True)

    def add_pc(self):
        employee = make_user("pc@alpha.test", Role.EMPLOYEE, self.org, "Hidden Person")
        return make_device(employee, last_seen=timezone.now())

    def test_warns_when_totals_were_never_built(self):
        self.add_pc()
        self.assertContains(self.dashboard(), "Totals out of date")

    def test_warns_when_the_last_build_is_old(self):
        self.add_pc()
        SummaryRun.objects.create(pk=1, started_at=timezone.now() - timedelta(minutes=3))
        self.assertContains(self.dashboard(), "Totals out of date")

    def test_no_warning_when_the_build_is_recent(self):
        self.add_pc()
        SummaryRun.objects.create(pk=1, started_at=timezone.now() - timedelta(seconds=30))
        self.assertNotContains(self.dashboard(), "Totals out of date")

    def test_no_warning_when_there_is_no_active_pc(self):
        device = self.add_pc()
        device.is_active = False
        device.save()
        self.assertNotContains(self.dashboard(), "Totals out of date")

    def test_does_not_say_all_clear_while_totals_are_out_of_date(self):
        self.add_pc()
        response = self.dashboard()
        self.assertContains(response, "Totals out of date")
        self.assertNotContains(response, "All clear")

    def test_no_employee_data_on_the_platform_page(self):
        self.add_pc()
        response = self.dashboard()
        self.assertNotContains(response, "Hidden Person")
        self.assertNotContains(response, "pc@alpha.test")

    def reasons(self, organization):
        for item in self.dashboard().context["report"]["attention"]:
            if item["organization"].pk == organization.pk:
                return item["reasons"]
        return []

    def age(self, user, days):
        moment = timezone.now() - timedelta(days=days, hours=1)
        User.objects.filter(pk=user.pk).update(date_joined=moment)
        Membership.objects.filter(user=user).update(created_at=moment)

    def test_invitation_four_days_old_is_listed_and_two_days_is_not(self):
        old, _ = self.invite("old@alpha.test")
        young, _ = self.invite("young@beta.test", self.other)
        self.age(old, 4)
        self.age(young, 2)
        self.assertEqual(self.reasons(self.org), ["Invitation not accepted for 4 days"])
        self.assertEqual(self.reasons(self.other), [])

    def test_a_fresh_invitation_to_an_old_removed_account_is_not_overdue(self):
        user = make_user("back@alpha.test", Role.ADMIN, self.org, "Back Again")
        self.age(user, 90)
        Membership.objects.filter(user=user).update(status=MembershipStatus.ENDED, end_reason="removed")
        User.objects.filter(pk=user.pk).update(is_active=False)
        self.invite("back@alpha.test")  # invited again today
        self.assertEqual(self.reasons(self.org), [])


class RenameTests(Base):
    """SA6."""

    def rename(self, name, organization=None, **extra):
        pk = (organization or self.org).pk
        return self.client.post(reverse("organization_edit", args=[pk]), {"name": name, **extra})

    def assert_not_renamed(self):
        self.org.refresh_from_db()
        self.assertEqual(self.org.name, "Alpha")
        self.assertFalse(AuditLog.objects.filter(action="organization.updated").exists())

    def test_rename_saves_and_writes_one_audit_entry_for_that_organization(self):
        response = self.rename("Alpha Ltd")
        self.assertRedirects(response, reverse("organization_detail", args=[self.org.pk]))
        self.org.refresh_from_db()
        self.assertEqual(self.org.name, "Alpha Ltd")
        entry = AuditLog.objects.get(action="organization.updated")
        self.assertEqual((entry.actor, entry.organization), (self.root, self.org))

    def test_saving_the_same_name_writes_no_audit_entry(self):
        self.rename("Alpha")
        self.rename("  Alpha  ")
        self.assert_not_renamed()

    def test_taking_another_organizations_name_is_a_form_error(self):
        response = self.rename("Beta")
        self.assertEqual(response.status_code, 200)
        self.assertIn("name", response.context["form"].errors)
        self.assert_not_renamed()

    def test_blank_or_over_long_name_is_refused(self):
        for name in ("", "   ", "n" * 201):
            with self.subTest(name=name[:5]):
                self.assertEqual(self.rename(name).status_code, 200)
        self.assert_not_renamed()

    def test_extra_fields_cannot_change_status_or_token(self):
        self.rename("Alpha Ltd", is_active="", enrollment_token_hash="a" * 64, id=self.other.pk)
        self.org.refresh_from_db()
        self.assertEqual((self.org.is_active, self.org.enrollment_token_hash), (True, ""))
        self.other.refresh_from_db()
        self.assertEqual(self.other.name, "Beta")

    def test_audit_failure_keeps_the_old_name(self):
        with mock.patch("organizations.services.record_event", side_effect=RuntimeError("db down")):
            with self.assertRaises(RuntimeError):
                self.rename("Alpha Ltd")
        self.assert_not_renamed()

    def test_an_admin_cannot_rename_their_own_or_another_organization(self):
        self.client.force_login(self.admin)
        for organization in (self.org, self.other):
            self.assertEqual(self.rename("Taken Over", organization).status_code, 403)
            self.assertEqual(self.client.get(reverse("organization_edit", args=[organization.pk])).status_code, 403)
        self.client.logout()
        self.assertEqual(self.rename("Taken Over").status_code, 302)
        self.assert_not_renamed()

    def test_unknown_organization_is_not_found(self):
        self.assertEqual(self.client.get(reverse("organization_edit", args=[999999])).status_code, 404)


class OrganizationNoticeTests(Base):
    """SA7: deactivate and reactivate."""

    def switch(self, active):
        return self.client.post(
            reverse("organization_set_active", args=[self.org.pk]), {"active": "1" if active else "0"}
        )

    def test_only_this_organizations_working_admins_are_told_one_message_each(self):
        make_user("second@alpha.test", Role.ADMIN, self.org)
        gone = make_user("gone@alpha.test", Role.ADMIN, self.org)
        User.objects.filter(pk=gone.pk).update(is_active=False)
        make_user("mgr@alpha.test", Role.MANAGER, self.org)
        make_user("emp@alpha.test", Role.EMPLOYEE, self.org)
        self.invite("pending@alpha.test")
        self.switch(False)
        self.assertEqual(sorted(m.to for m in mail.outbox), [["admin@alpha.test"], ["second@alpha.test"]])
        self.assertTrue(all("deactivated" in m.body and not m.cc and not m.bcc for m in mail.outbox))

    def test_reactivation_is_told_too_and_a_repeat_sends_nothing(self):
        self.switch(False)
        self.switch(False)
        self.assertEqual(len(mail.outbox), 1)
        self.switch(True)
        self.switch(True)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("activated again", mail.outbox[1].body)

    @override_settings(EMAIL_BACKEND=BROKEN_MAIL)
    def test_mail_failure_does_not_undo_the_deactivation(self):
        with self.assertLogs("organizations.notices", "ERROR"):
            response = self.switch(False)
        self.assertEqual(response.status_code, 302)
        self.org.refresh_from_db()
        self.assertFalse(self.org.is_active)
        self.assertTrue(AuditLog.objects.filter(action="organization.deactivated", organization=self.org).exists())

    def test_no_email_when_the_change_is_rolled_back(self):
        with mock.patch("organizations.services.record_event", side_effect=RuntimeError("db down")):
            with self.assertRaises(RuntimeError):
                self.switch(False)
        self.org.refresh_from_db()
        self.assertTrue(self.org.is_active)
        self.assertEqual(mail.outbox, [])

    @override_settings(EMAIL_BACKEND=REFUSING_MAIL)
    def test_a_refused_address_is_not_written_to_the_log(self):
        with self.assertLogs("organizations.notices", "ERROR") as logs:
            self.switch(False)
        self.assertNotIn("admin@alpha.test", "\n".join(logs.output))


class AccountNoticeTests(Base):
    """SA7: changes to an Admin's own account."""

    def edit(self, email="admin@alpha.test", full_name="Alpha Admin", user=None):
        return self.client.post(
            reverse("organization_admin_edit", args=[(user or self.admin).pk]),
            {"email": email, "full_name": full_name},
        )

    def switch(self, active, user=None):
        return self.client.post(
            reverse("organization_admin_set_active", args=[(user or self.admin).pk]),
            {"active": "1" if active else "0"},
        )

    def recipients(self):
        return sorted(m.to[0] for m in mail.outbox)

    def test_email_change_tells_the_old_and_the_new_address_separately(self):
        self.edit(email="moved@alpha.test")
        self.assertEqual(self.recipients(), ["admin@alpha.test", "moved@alpha.test"])
        self.assertTrue(all(len(m.to) == 1 for m in mail.outbox))

    def test_name_change_tells_the_admin_once(self):
        self.edit(full_name="Renamed")
        self.assertEqual(self.recipients(), ["admin@alpha.test"])

    def test_saving_without_a_change_sends_nothing(self):
        self.edit(email="ADMIN@alpha.test")
        self.assertEqual(mail.outbox, [])

    def test_refused_edit_sends_nothing(self):
        self.edit(email="root@sa.test")
        self.assertEqual(mail.outbox, [])

    def test_a_deactivated_admin_is_told_when_their_sign_in_email_is_changed(self):
        User.objects.filter(pk=self.admin.pk).update(is_active=False)
        self.edit(email="moved@alpha.test")
        self.assertIn("admin@alpha.test", self.recipients())

    def test_turning_an_account_off_and_on_tells_only_that_admin_once_each(self):
        make_user("second@alpha.test", Role.ADMIN, self.org)
        self.switch(False)
        self.switch(False)
        self.assertEqual(self.recipients(), ["admin@alpha.test"])
        self.switch(True)
        self.switch(True)
        self.assertEqual(self.recipients(), ["admin@alpha.test"] * 2)

    def test_a_refused_switch_of_a_pending_invitation_sends_nothing(self):
        user, _ = self.invite("p@alpha.test")
        self.switch(True, user)
        self.assertEqual(mail.outbox, [])

    @override_settings(EMAIL_BACKEND=BROKEN_MAIL)
    def test_mail_failure_does_not_undo_an_edit_or_a_deactivation(self):
        with self.assertLogs("organizations.notices", "ERROR"):
            self.assertEqual(self.edit(full_name="Renamed").status_code, 302)
            self.assertEqual(self.switch(False).status_code, 302)
        self.admin.refresh_from_db()
        self.assertEqual((self.admin.full_name, self.admin.is_active), ("Renamed", False))

    def test_another_admin_can_neither_change_the_account_nor_cause_mail(self):
        self.client.force_login(self.other_admin)
        self.assertEqual(self.edit(email="stolen@beta.test").status_code, 403)
        self.assertEqual(self.switch(False).status_code, 403)
        self.assertEqual(mail.outbox, [])


class InvitationHealthTests(Base):
    """SA8."""

    def setUp(self):
        super().setUp()
        self.user, self.membership = self.invite("p@alpha.test")

    def note(self):
        response = self.client.get(reverse("organization_detail", args=[self.org.pk]))
        return next(a.invitation_note for a in response.context["admins"] if a.pk == self.user.pk)

    def aged(self, **delta):
        Membership.objects.filter(pk=self.membership.pk).update(created_at=timezone.now() - timedelta(**delta))

    def test_shows_the_age_and_when_the_code_expires_in_ist(self):
        self.aged(days=3, hours=1)
        # 13:36 UTC is 19:06 IST.
        ActivationCode.objects.filter(membership=self.membership).update(
            expires_at=datetime(2099, 1, 5, 13, 36, tzinfo=dt_timezone.utc)
        )
        self.assertEqual(self.note(), "Invited 3 days ago · code expires 5 Jan 2099, 07:06 PM")

    def test_age_wording_for_today_and_one_day(self):
        self.assertTrue(self.note().startswith("Invited today · "))
        self.aged(days=1, hours=1)
        self.assertTrue(self.note().startswith("Invited 1 day ago · "))

    def test_expired_code_asks_for_a_resend(self):
        ActivationCode.objects.filter(membership=self.membership).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(self.note(), "Invited today · code expired, resend it")

    def test_code_locked_after_five_wrong_tries_asks_for_a_resend(self):
        ActivationCode.objects.filter(membership=self.membership).update(attempts=5)
        self.assertEqual(self.note(), "Invited today · code locked, resend it")

    def test_resend_replaces_an_expired_state(self):
        ActivationCode.objects.filter(membership=self.membership).update(
            expires_at=timezone.now() - timedelta(hours=1)
        )
        self.client.post(reverse("organization_admin_resend_invite", args=[self.user.pk]))
        self.assertIn("code expires", self.note())

    def test_activated_admin_has_no_invitation_note(self):
        response = self.client.get(reverse("organization_detail", args=[self.org.pk]))
        notes = {a.email: a.invitation_note for a in response.context["admins"]}
        self.assertEqual(notes["admin@alpha.test"], "")

    def test_the_page_offers_resend_inline_and_never_shows_the_code(self):
        code = re.search(r"(?<!\d)\d{8}(?!\d)", self.resend_and_read()).group()
        page = self.client.get(reverse("organization_detail", args=[self.org.pk]))
        self.assertContains(page, reverse("organization_admin_resend_invite", args=[self.user.pk]))
        self.assertNotContains(page, code)

    def resend_and_read(self):
        self.client.post(reverse("organization_admin_resend_invite", args=[self.user.pk]))
        return mail.outbox[-1].body


class ActivateConfirmTests(Base):
    """SA9."""

    def setUp(self):
        super().setUp()
        Organization.objects.filter(pk=self.org.pk).update(is_active=False)

    def activate_form(self, url):
        page = self.client.get(url).content.decode()
        action = reverse("organization_set_active", args=[self.org.pk])
        return re.search(rf'<form[^>]*action="{action}"[^>]*>', page).group()

    def test_activate_asks_first_and_says_what_happens_on_list_and_detail(self):
        for url in (reverse("organization_list"), reverse("organization_detail", args=[self.org.pk])):
            with self.subTest(url=url):
                form = self.activate_form(url)
                self.assertIn('data-confirm="Activate Alpha?', form)
                self.assertIn("sign in again", form)
                self.assertIn('data-confirm-label="Activate"', form)
                self.assertNotIn("data-confirm-danger", form)

    def test_a_quote_in_the_name_cannot_break_out_of_the_confirm_text(self):
        Organization.objects.filter(pk=self.org.pk).update(name='A" onmouseover="x()')
        form = self.activate_form(reverse("organization_list"))
        self.assertNotIn('onmouseover="x()', form)
