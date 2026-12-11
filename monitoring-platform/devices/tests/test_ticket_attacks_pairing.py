"""A16 + E4 attacks: parallel setup, and nobody sees or takes another person's PC."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.tests.factories import PASSWORD, make_org, make_user
from audit.models import AuditLog
from devices.models import Device, PairingRequest, SetupWindow
from devices.pairing import (
    ensure_setup_window,
    issue_enrollment_token,
    issue_install_token,
    open_setup_window,
    poll_pairing,
    waiting_pcs_for,
)
from devices.services import revoke_device

URL = "/api/agent/v1/pairing/requests/"


class PairingAttackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.other_org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.one = make_user("one@a.test", Role.EMPLOYEE, cls.org)
        cls.two = make_user("two@a.test", Role.EMPLOYEE, cls.org)
        cls.three = make_user("three@a.test", Role.EMPLOYEE, cls.org)
        cls.emp_b = make_user("e@b.test", Role.EMPLOYEE, cls.other_org)

    def setUp(self):
        cache.clear()

    def post_request(self, token, name, **extra):
        body = {"org_token": token, "device_name": name, "os_version": "Windows 11", "agent_version": "0.1.0", **extra}
        return APIClient().post(URL, body, format="json", secure=True)

    def ask(self, token, name, **extra):
        response = self.post_request(token, name, **extra)
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def download(self, user):
        return issue_install_token(ensure_setup_window(user))

    def names(self, user):
        return sorted(pc.device_name for pc in waiting_pcs_for(user))

    def approve(self, user, request_id, password=PASSWORD):
        self.client.force_login(user)
        return self.client.post(reverse("pairing_approve", args=[request_id]), {"current_password": password})

    def test_two_employees_complete_pairing_side_by_side_with_their_own_credentials(self):
        first = self.ask(self.download(self.one), "PC-ONE")
        second = self.ask(self.download(self.two), "PC-TWO")
        self.approve(self.one, first["request_id"])
        self.approve(self.two, second["request_id"])
        a = poll_pairing(first["request_id"], first["poll_token"])
        b = poll_pairing(second["request_id"], second["poll_token"])
        self.assertEqual((a["status"], b["status"]), ("approved", "approved"))
        self.assertNotEqual(a["credential"], b["credential"])
        self.assertEqual(
            sorted((d.name, d.user.email) for d in Device.objects.all()),
            [("PC-ONE", "one@a.test"), ("PC-TWO", "two@a.test")],
        )

    def test_posting_another_employees_request_id_with_own_password_takes_nothing(self):
        theirs = self.ask(self.download(self.one), "PC-ONE")
        self.download(self.two)
        self.approve(self.two, theirs["request_id"])
        self.assertEqual(Device.objects.count(), 0)
        self.assertEqual(PairingRequest.objects.get(pk=theirs["request_id"]).status, PairingRequest.Status.PENDING)
        self.assertFalse(AuditLog.objects.filter(action="device.pairing_approved").exists())

    def test_dashboard_page_never_names_another_employees_pc(self):
        self.ask(self.download(self.one), "SECRET-HOST-ONE")
        self.download(self.two)
        self.client.force_login(self.two)
        self.assertNotContains(self.client.get(reverse("dashboard_me")), "SECRET-HOST-ONE")

    def test_client_supplied_owner_fields_are_refused_and_nothing_is_recorded(self):
        token = self.download(self.one)
        for extra in ({"intended_user": self.two.pk}, {"employee_id": self.two.pk}, {"organization_id": self.other_org.pk}):
            self.assertEqual(self.post_request(token, "PC-ONE", **extra).status_code, 400)
        self.assertEqual(PairingRequest.objects.count(), 0)

    def test_own_pc_id_with_a_wrong_password_connects_nothing(self):
        mine = self.ask(self.download(self.one), "PC-ONE")
        self.approve(self.one, mine["request_id"], password="not-the-password")
        self.assertEqual(Device.objects.count(), 0)

    def test_a_token_of_a_deactivated_employee_is_refused(self):
        token = self.download(self.one)
        self.one.is_active = False
        self.one.save()
        self.assertEqual(self.post_request(token, "PC").status_code, 400)
        self.assertEqual(PairingRequest.objects.count(), 0)

    def test_the_token_of_a_replaced_download_is_refused(self):
        old = self.download(self.one)
        self.download(self.one)
        self.assertEqual(self.post_request(old, "PC").status_code, 400)

    def test_it_installed_pc_shows_to_one_admin_window_and_not_to_a_self_opened_one(self):
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        open_setup_window(self.admin, self.one)
        self.download(self.two)
        self.assertEqual(self.names(self.one), ["IT-PC"])
        self.assertEqual(self.names(self.two), [])

    def test_it_installed_pc_is_hidden_from_both_when_the_admin_opens_two(self):
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        open_setup_window(self.admin, self.one)
        open_setup_window(self.admin, self.two)
        self.assertEqual((self.names(self.one), self.names(self.two)), ([], []))

    def test_second_window_posting_it_pc_id_cannot_approve_it(self):
        request = self.ask(issue_enrollment_token(self.org), "IT-PC")
        open_setup_window(self.admin, self.one)
        self.download(self.two)
        self.approve(self.two, request["request_id"])
        self.assertEqual(Device.objects.count(), 0)

    def test_an_expired_admin_window_of_a_colleague_does_not_hide_the_it_pc(self):
        open_setup_window(self.admin, self.two, now=timezone.now() - timedelta(hours=2))
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        open_setup_window(self.admin, self.one)
        self.assertEqual(self.names(self.one), ["IT-PC"])

    def test_another_organizations_admin_window_does_not_hide_the_it_pc(self):
        open_setup_window(self.admin_b, self.emp_b)
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        open_setup_window(self.admin, self.one)
        self.assertEqual(self.names(self.one), ["IT-PC"])
        self.assertEqual(self.names(self.emp_b), [])

    def test_revoking_one_pc_leaves_a_colleagues_waiting_request_pending(self):
        first = self.ask(self.download(self.one), "SHARED-NAME")
        self.approve(self.one, first["request_id"])
        waiting = self.ask(self.download(self.two), "SHARED-NAME")
        revoke_device(self.admin, Device.objects.get(user=self.one))
        self.assertEqual(PairingRequest.objects.get(pk=waiting["request_id"]).status, PairingRequest.Status.PENDING)

    def test_manager_and_anonymous_cannot_open_a_setup_window(self):
        url = reverse("monitoring_setup_start", args=[self.one.pk])
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(SetupWindow.objects.count(), 0)

    def test_another_organizations_admin_gets_404_and_opens_nothing(self):
        self.client.force_login(self.admin_b)
        response = self.client.post(reverse("monitoring_setup_start", args=[self.one.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(SetupWindow.objects.count(), 0)
