"""Adversarial tests for A19: the person page and the Deployment page offer the same action."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from devices.models import MonitoringStart, SetupWindow
from devices.tests.test_setup import make_device


class SetupRowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org)

    def setUp(self):
        cache.clear()
        self.client.force_login(self.admin)
        self.now = timezone.now()

    def online(self, **fields):
        return self.device(last_seen=self.now, **fields)

    def offline(self, **fields):
        return self.device(last_seen=self.now - timedelta(hours=2), **fields)

    def device(self, last_seen, error="", state=""):
        device = make_device(self.emp, last_seen=last_seen)
        device.last_error_code, device.monitoring_state = error, state
        device.save()
        return device

    def start(self, device, status, authorized=False):
        return MonitoringStart.objects.create(
            organization=self.org, user=self.emp, device=device, status=status,
            expires_at=self.now + timedelta(minutes=10),
            authorized_until=self.now + timedelta(hours=4) if authorized else None,
        )

    def offered(self):
        """Which actions each of the two pages offers for the employee."""
        actions = {
            "start": reverse("admin_monitoring_start", args=[self.emp.pk]),
            "setup": reverse("monitoring_setup_start", args=[self.emp.pk]),
        }
        pages = (reverse("person_detail", args=[self.emp.pk]), reverse("deployment"))
        found = []
        for page in pages:
            html = self.client.get(page).content.decode()
            found.append({name for name, url in actions.items() if f'action="{url}"' in html})
        return found

    def assert_both_offer(self, expected):
        person_page, deployment_page = self.offered()
        self.assertEqual(person_page, expected, "person page")
        self.assertEqual(deployment_page, expected, "deployment page")

    def test_no_pc_offers_the_setup_link_only(self):
        self.assert_both_offer({"setup"})

    def test_open_window_offers_resend_on_both_pages(self):
        SetupWindow.objects.create(organization=self.org, user=self.emp, expires_at=self.now + timedelta(minutes=5))
        self.assert_both_offer({"setup"})
        self.assertContains(self.client.get(reverse("person_detail", args=[self.emp.pk])), "Resend link")

    def test_ready_pc_offers_start(self):
        self.online()
        self.assert_both_offer({"start"})

    def test_offline_idle_pc_offers_start_on_both(self):
        self.offline()
        self.assert_both_offer({"start"})

    def test_agent_error_offers_no_start(self):
        self.online(error="capture_failed")
        self.assert_both_offer(set())

    def test_waiting_for_consent_offers_no_start(self):
        self.start(self.online(), MonitoringStart.Status.AWAITING_CONSENT)
        self.assert_both_offer(set())

    def test_starting_offers_no_start(self):
        self.start(self.online(), MonitoringStart.Status.PENDING)
        self.assert_both_offer(set())

    def test_start_sent_to_an_offline_pc_offers_no_second_start(self):
        """The employee already approved and the start is waiting for the PC: it has been asked for."""
        self.start(self.offline(), MonitoringStart.Status.PENDING)
        self.assert_both_offer(set())

    def test_running_monitoring_offers_no_start(self):
        for state in ("active", "paused_hours"):
            with self.subTest(state=state):
                MonitoringStart.objects.all().delete()
                self.emp.devices.all().delete()
                self.start(self.online(state=state), MonitoringStart.Status.CONFIRMED, authorized=True)
                self.assert_both_offer(set())

    def test_running_monitoring_on_a_pc_that_dropped_offline_offers_no_start(self):
        """The authorization is still running; the PC only lost its network for a while."""
        self.start(self.offline(state="active"), MonitoringStart.Status.CONFIRMED, authorized=True)
        self.assert_both_offer(set())

    def test_deactivated_employee_page_offers_nothing(self):
        self.online()
        User.objects.filter(pk=self.emp.pk).update(is_active=False)
        person_page, _ = self.offered()
        self.assertEqual(person_page, set())

    def test_another_organizations_pc_does_not_change_the_row(self):
        other = make_org("Org B")
        device = self.online()
        type(device).objects.filter(pk=device.pk).update(organization=other)
        self.assert_both_offer({"setup"})
