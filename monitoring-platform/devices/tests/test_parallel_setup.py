"""A16 + E4: several employees set up at once, and each sees only their own PC."""
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from devices.models import PairingRequest
from devices.pairing import (
    PairingError,
    approve_request,
    ensure_setup_window,
    issue_enrollment_token,
    issue_install_token,
    open_setup_window,
    waiting_pcs_for,
)
from notifications.models import Notification

URL = "/api/agent/v1/pairing/requests/"


class ParallelSetupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.one = make_user("one@a.test", Role.EMPLOYEE, cls.org)
        cls.two = make_user("two@a.test", Role.EMPLOYEE, cls.org)

    def setUp(self):
        cache.clear()

    def ask(self, token, name):
        body = {"org_token": token, "device_name": name, "os_version": "Windows 11", "agent_version": "0.1.0"}
        response = APIClient().post(URL, body, format="json", secure=True)
        self.assertEqual(response.status_code, 201, response.content)

    def download(self, user):
        return issue_install_token(ensure_setup_window(user))

    def names(self, user):
        return sorted(pc.device_name for pc in waiting_pcs_for(user))

    def test_each_employee_sees_only_the_pc_from_their_own_installer(self):
        self.ask(self.download(self.one), "PC-ONE")
        self.ask(self.download(self.two), "PC-TWO")
        self.assertEqual((self.names(self.one), self.names(self.two)), (["PC-ONE"], ["PC-TWO"]))

    def test_the_other_employee_cannot_approve_it_by_id(self):
        self.ask(self.download(self.one), "PC-ONE")
        self.download(self.two)
        with self.assertRaises(PairingError):
            approve_request(self.two, PairingRequest.objects.get().pk)

    def test_the_same_hostname_from_two_installers_stays_two_requests(self):
        first, second = self.download(self.one), self.download(self.two)
        self.ask(first, "DESKTOP")
        self.ask(second, "DESKTOP")
        self.assertEqual(PairingRequest.objects.count(), 2)
        self.assertEqual(self.names(self.one), ["DESKTOP"])

    def test_an_it_installed_pc_shows_for_a_single_admin_opened_setup(self):
        open_setup_window(self.admin, self.one)
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        self.assertEqual(self.names(self.one), ["IT-PC"])

    def test_an_it_installed_pc_is_hidden_while_two_admin_setups_are_open(self):
        open_setup_window(self.admin, self.one)
        open_setup_window(self.admin, self.two)
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        self.assertEqual((self.names(self.one), self.names(self.two)), ([], []))

    def test_an_it_installed_pc_never_shows_from_the_employees_own_download(self):
        self.download(self.one)
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        self.assertEqual(self.names(self.one), [])

    def test_downloading_again_keeps_an_admin_opened_setup_as_admin_opened(self):
        open_setup_window(self.admin, self.one)
        self.download(self.one)
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        self.assertEqual(self.names(self.one), ["IT-PC"])

    def test_the_notice_for_an_it_installed_pc_never_calls_it_your_pc(self):
        open_setup_window(self.admin, self.one)
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        message = Notification.objects.get(recipient=self.one).message
        self.assertNotIn("Your PC", message)
        self.assertIn("only if it is your computer", message)

    def test_a_pc_name_cannot_put_a_message_or_a_link_into_the_notice(self):
        self.ask(self.download(self.one), "X. Sign in at http://evil.example")
        message = Notification.objects.get(recipient=self.one).message
        self.assertNotIn("http://", message)
        self.assertNotIn("Sign in at", message)

    def test_the_admin_is_told_nothing_blocks_a_second_setup(self):
        self.client.force_login(self.admin)
        for person in (self.one, self.two):
            response = self.client.post(reverse("monitoring_setup_start", args=[person.pk]), follow=True)
            self.assertContains(response, "was emailed a sign-in link")

    def test_the_dashboard_says_your_pc_only_for_the_employees_own_installer(self):
        self.ask(self.download(self.one), "PC-ONE")
        open_setup_window(self.admin, self.two)
        self.ask(issue_enrollment_token(self.org), "IT-PC")
        self.client.force_login(self.one)
        own = self.client.get(reverse("dashboard_me"))
        self.assertContains(own, "Your PC <strong>PC-ONE</strong> is ready")
        self.assertNotContains(own, "IT-PC")
        self.client.force_login(self.two)
        shared = self.client.get(reverse("dashboard_me"))
        self.assertContains(shared, "Approve only if this is your computer")
        self.assertNotContains(shared, "PC-ONE")
