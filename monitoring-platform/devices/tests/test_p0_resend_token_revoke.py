"""Attacks on A15 (Resend link), A17 (token page re-post and filters) and A18 (revoke scope)."""
import secrets
from datetime import timedelta
from unittest.mock import patch

from django.conf import settings
from django.contrib.messages import get_messages
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from audit.models import AuditLog
from devices.models import Device, PairingRequest, SetupWindow
from devices.pairing import (
    approve_request,
    create_pairing_request,
    issue_install_token,
    open_setup_window,
    organization_for_token,
    poll_pairing,
    waiting_pcs_for,
)
from workforce.services import set_person_active


def make_pc(user, name, active=True):
    return Device.objects.create(
        organization=user.organization,
        user=user,
        name=name,
        os_version="Windows 11",
        agent_version="0.1.0",
        credential_hash=secrets.token_hex(32),
        credential_expires_at=timezone.now() + timedelta(days=30),
        is_active=active,
    )


def pc_details(name):
    return {"device_name": name, "os_version": "Windows 11", "agent_version": "0.1.0"}


def messages_of(response):
    return [(m.level_tag, str(m)) for m in get_messages(response.wsgi_request)]


class ResendLinkTests(TestCase):
    """A15: Resend reuses or extends the employee's own open window and sends the email."""

    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org_a)
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org_a, "Employee A")
        cls.other = make_user("o@a.test", Role.EMPLOYEE, cls.org_a, "Other Person")

    def setUp(self):
        cache.clear()
        self.client.force_login(self.admin)

    def send(self, person):
        return self.client.post(reverse("monitoring_setup_start", args=[person.pk]))

    def window_almost_over(self):
        """The employee's window, opened 29 minutes ago, so 1 minute is left."""
        window = open_setup_window(self.admin, self.emp, now=timezone.now() - timedelta(minutes=29))
        return window

    def test_resend_while_own_window_is_open_sends_the_email_again(self):
        self.send(self.emp)
        response = self.send(self.emp)
        self.assertEqual([m.to for m in mail.outbox], [["e@a.test"], ["e@a.test"]])
        self.assertNotIn("Another setup is still open", " ".join(text for _, text in messages_of(response)))
        self.assertEqual(SetupWindow.objects.filter(closed_at__isnull=True).get().user, self.emp)

    def test_resend_reuses_the_window_and_gives_a_full_time_again(self):
        window = self.window_almost_over()
        before = timezone.now()
        self.send(self.emp)
        window.refresh_from_db()
        self.assertEqual(SetupWindow.objects.count(), 1)
        self.assertIsNone(window.closed_at)
        self.assertGreaterEqual(window.expires_at, before + timedelta(minutes=30))
        self.assertLessEqual(window.expires_at, timezone.now() + timedelta(minutes=30))

    def test_a_pc_can_still_be_approved_after_the_old_end_of_a_resent_window(self):
        self.window_almost_over()
        self.send(self.emp)
        ten_minutes_later = timezone.now() + timedelta(minutes=10)
        create_pairing_request(pc_details("LAPTOP-E"), self.org_a, now=ten_minutes_later)
        self.assertEqual(waiting_pcs_for(self.emp, now=ten_minutes_later).get().device_name, "LAPTOP-E")

    def test_resend_does_not_break_the_installer_the_employee_already_downloaded(self):
        window = self.window_almost_over()
        token = issue_install_token(window)
        self.send(self.emp)
        self.assertEqual(organization_for_token(token), self.org_a)

    def test_resend_after_the_window_ran_out_opens_a_fresh_one(self):
        old = open_setup_window(self.admin, self.emp, now=timezone.now() - timedelta(minutes=31))
        self.send(self.emp)
        old.refresh_from_db()
        self.assertIsNotNone(old.closed_at)
        fresh = SetupWindow.objects.get(user=self.emp, closed_at__isnull=True)
        self.assertNotEqual(fresh.pk, old.pk)
        self.assertEqual(len(mail.outbox), 1)

    def test_setting_up_another_employee_leaves_the_open_window_alone(self):
        window = self.window_almost_over()
        ends = window.expires_at
        self.send(self.other)
        self.assertEqual([m.to for m in mail.outbox], [["o@a.test"]])
        window.refresh_from_db()
        self.assertEqual((window.user, window.expires_at, window.closed_at), (self.emp, ends, None))
        self.assertTrue(SetupWindow.objects.filter(user=self.other, closed_at__isnull=True).exists())

    def test_another_organizations_admin_cannot_resend_or_extend(self):
        window = self.window_almost_over()
        ends = window.expires_at
        self.client.force_login(self.admin_b)
        self.assertEqual(self.send(self.emp).status_code, 404)
        window.refresh_from_db()
        self.assertEqual(window.expires_at, ends)
        self.assertEqual(mail.outbox, [])

    def test_manager_and_the_employee_cannot_resend_or_extend(self):
        window = self.window_almost_over()
        ends = window.expires_at
        for user in (self.manager, self.emp, self.other):
            self.client.force_login(user)
            self.assertEqual(self.send(self.emp).status_code, 403)
        window.refresh_from_db()
        self.assertEqual(window.expires_at, ends)
        self.assertEqual(mail.outbox, [])

    def test_a_failed_email_on_resend_is_not_reported_as_sent(self):
        self.window_almost_over()
        with patch("devices.services.send_mail", side_effect=OSError("down")), self.assertLogs("devices", "WARNING") as logs:
            response = self.send(self.emp)
        self.assertEqual([level for level, _ in messages_of(response)], ["error"])
        self.assertEqual(AuditLog.objects.get(action="monitoring_setup.started").detail, "email failed")
        self.assertNotIn("e@a.test", " ".join(logs.output))

    def test_extending_the_window_is_audited_as_the_admins_action(self):
        window = self.window_almost_over()
        earlier = list(AuditLog.objects.values_list("pk", flat=True))
        self.send(self.emp)
        entry = AuditLog.objects.exclude(pk__in=earlier).get(action="setup_window.opened")
        self.assertEqual((entry.actor, entry.organization, entry.target_id), (self.admin, self.org_a, str(window.pk)))


class NewTokenPageTests(TestCase):
    """A17: a refresh never changes the token. Filters work after making a token."""

    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org_a)

    def setUp(self):
        cache.clear()
        self.client.force_login(self.admin)

    def stored_hash(self):
        self.org_a.refresh_from_db()
        return self.org_a.enrollment_token_hash

    def make_token(self):
        return self.client.post(reverse("deployment_token_new"))

    def test_making_a_token_answers_with_a_redirect_and_not_a_page_to_re_post(self):
        response = self.make_token()
        self.assertRedirects(response, reverse("deployment"), fetch_redirect_response=False)
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_refreshing_after_making_a_token_changes_nothing(self):
        self.make_token()
        stored = self.stored_hash()
        token = self.client.get(reverse("deployment")).context["token"]
        self.assertEqual(organization_for_token(token), self.org_a)
        for _ in range(3):
            self.assertNotContains(self.client.get(reverse("deployment")), token)
        self.assertEqual(self.stored_hash(), stored)
        self.assertEqual(AuditLog.objects.filter(action="enrollment_token.issued").count(), 1)

    def test_the_shown_token_is_removed_from_the_session(self):
        self.make_token()
        token = self.client.get(reverse("deployment")).context["token"]
        self.assertNotIn(token, list(self.client.session.values()))

    def test_filters_work_after_making_a_token(self):
        self.make_token()
        self.client.get(reverse("deployment"))
        stored = self.stored_hash()
        response = self.client.get(reverse("deployment"), {"q": "ada", "install": "waiting", "connection": "offline"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["token"])
        self.assertEqual(self.stored_hash(), stored)

    def test_another_admin_signing_in_on_the_same_browser_never_sees_an_unviewed_token(self):
        self.make_token()  # the redirect is never followed
        token = list(v for k, v in self.client.session.items() if not k.startswith("_"))[0]
        self.client.force_login(self.admin_b)
        response = self.client.get(reverse("deployment"))
        self.assertIsNone(response.context["token"])
        self.assertNotContains(response, token)

    def test_a_manager_cannot_make_a_token(self):
        self.make_token()
        stored = self.stored_hash()
        self.client.force_login(self.manager)
        self.assertEqual(self.make_token().status_code, 403)
        self.assertEqual(self.stored_hash(), stored)

    def test_the_token_never_reaches_a_log_or_the_redirect_address(self):
        with self.assertLogs(level="DEBUG") as logs:
            response = self.make_token()
            token = self.client.get(reverse("deployment")).context["token"]
            import logging

            logging.getLogger("test").debug("end")
        self.assertNotIn(token, " ".join(logs.output))
        self.assertNotIn(token, response.headers["Location"])


class RevokeKeepsOtherRequestsTests(TestCase):
    """A18: a revoke expires only that employee's requests."""

    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.ann = make_user("ann@a.test", Role.EMPLOYEE, cls.org_a)
        cls.bob = make_user("bob@a.test", Role.EMPLOYEE, cls.org_a)
        cls.emp_b = make_user("e@b.test", Role.EMPLOYEE, cls.org_b)

    def setUp(self):
        cache.clear()
        self.ann_pc = make_pc(self.ann, "ANN-PC")
        self.client.force_login(self.admin)

    def revoke_ann(self):
        self.assertEqual(self.client.post(reverse("device_revoke", args=[self.ann_pc.pk])).status_code, 302)

    def ask(self, name, organization=None):
        request, token = create_pairing_request(pc_details(name), organization or self.org_a)
        return request, token

    def status_of(self, request):
        return PairingRequest.objects.get(pk=request.pk).status

    def test_another_employees_first_pc_stays_waiting_and_can_be_approved(self):
        open_setup_window(self.admin, self.bob)
        request, _ = self.ask("BOB-PC")
        self.revoke_ann()
        self.assertEqual(self.status_of(request), "pending")
        self.assertEqual(approve_request(self.bob, request.pk).user, self.bob)

    def test_another_employees_known_pc_stays_waiting(self):
        make_pc(self.bob, "BOB-PC")
        request, _ = self.ask("BOB-PC")
        self.revoke_ann()
        self.assertEqual(self.status_of(request), "pending")

    def test_the_revoked_employees_own_waiting_request_expires(self):
        request, token = self.ask("ANN-PC")
        self.revoke_ann()
        self.assertEqual(poll_pairing(request.pk, token), {"status": "expired"})

    def test_a_pc_with_the_same_name_in_another_organization_is_untouched(self):
        request, _ = self.ask("ANN-PC", organization=self.org_b)
        self.revoke_ann()
        self.assertEqual(self.status_of(request), "pending")

    def test_an_approved_but_uncollected_credential_of_the_revoked_pc_is_never_handed_out(self):
        open_setup_window(self.admin, self.ann)
        request, token = self.ask("ANN-PC")
        approve_request(self.ann, request.pk)
        self.revoke_ann()
        reply = poll_pairing(request.pk, token)
        self.assertEqual(reply["status"], "expired")
        self.assertNotIn("credential", reply)

    def test_another_employees_approved_pc_still_collects_its_credential(self):
        open_setup_window(self.admin, self.bob)
        request, token = self.ask("BOB-PC")
        approve_request(self.bob, request.pk)
        self.revoke_ann()
        self.assertEqual(poll_pairing(request.pk, token)["status"], "approved")

    def test_another_employees_setup_window_stays_open(self):
        window = open_setup_window(self.admin, self.bob)
        self.revoke_ann()
        window.refresh_from_db()
        self.assertIsNone(window.closed_at)

    def test_deactivating_one_employee_keeps_another_employees_request(self):
        theirs, _ = self.ask("BOB-PC")
        mine, _ = self.ask("ANN-PC")
        set_person_active(self.admin, self.ann, False)
        self.assertEqual((self.status_of(theirs), self.status_of(mine)), ("pending", "expired"))

    def test_revoking_for_an_employee_with_two_pcs_expires_requests_from_both_only(self):
        make_pc(self.ann, "ANN-LAPTOP")
        first, _ = self.ask("ANN-PC")
        second, _ = self.ask("ANN-LAPTOP")
        theirs, _ = self.ask("BOB-PC")
        self.revoke_ann()
        self.assertEqual(
            [self.status_of(r) for r in (first, second, theirs)], ["expired", "expired", "pending"]
        )
