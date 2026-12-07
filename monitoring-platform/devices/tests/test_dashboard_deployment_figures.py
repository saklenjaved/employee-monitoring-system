"""UX-116: the Admin dashboard and the Deployment page give one number per label."""
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from devices.models import Device, MonitoringStart
from devices.tests.test_not_connected_filter import make_device


def collecting_pc(user, last_seen=None):
    """A PC with a confirmed start whose agent says it is collecting."""
    now = timezone.now()
    device = make_device(user, last_seen=last_seen or now, active=True)
    Device.objects.filter(pk=device.pk).update(monitoring_state="active")
    MonitoringStart.objects.create(
        organization=user.organization,
        user=user,
        device=device,
        status=MonitoringStart.Status.CONFIRMED,
        expires_at=now + timezone.timedelta(hours=1),
        authorized_until=now + timezone.timedelta(hours=8),
    )
    return device


class SameFiguresTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.on = make_user("on@a.test", Role.EMPLOYEE, cls.org_a, "Ona Collecting")
        cls.idle = make_user("idle@a.test", Role.EMPLOYEE, cls.org_a, "Ida Notstarted")
        cls.gone = make_user("gone@a.test", Role.EMPLOYEE, cls.org_a, "Gil Gone")
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org_a, "Mia Manager")
        cls.other = make_user("e@b.test", Role.EMPLOYEE, cls.org_b, "Bea Other")

    def setUp(self):
        collecting_pc(self.on)
        make_device(self.idle, last_seen=timezone.now(), active=True)
        # A deactivated employee whose PC was left active, a manager's PC and another organization's PC.
        collecting_pc(self.gone)
        collecting_pc(self.manager)
        collecting_pc(self.other)
        User.objects.filter(pk=self.gone.pk).update(is_active=False)
        self.client.force_login(self.admin)

    def pages(self):
        live = self.client.get(reverse("dashboard_organization")).context["live"]
        deployment = self.client.get(reverse("deployment"))
        return live, deployment

    def test_monitoring_active_is_the_same_number_on_both_pages(self):
        live, deployment = self.pages()
        self.assertEqual(live["monitoring_active_count"], 1)
        self.assertEqual(deployment.context["summary"]["monitoring_active"], 1)

    def test_two_pcs_of_one_employee_count_once_on_both_pages(self):
        collecting_pc(self.on)
        live, deployment = self.pages()
        self.assertEqual(live["monitoring_active_count"], 1)
        self.assertEqual(deployment.context["summary"]["monitoring_active"], 1)

    def test_the_most_recently_seen_pc_decides_on_both_pages(self):
        Device.objects.filter(user=self.on).update(last_seen_at=timezone.now() - timezone.timedelta(days=2))
        make_device(self.on, last_seen=timezone.now(), active=True)  # newer PC, never started
        live, deployment = self.pages()
        self.assertEqual(live["monitoring_active_count"], 0)
        self.assertEqual(deployment.context["summary"]["monitoring_active"], 0)

    def test_each_total_is_labelled_by_what_it_counts(self):
        live, deployment = self.pages()
        self.assertEqual((live["employee_count"], live["active_count"]), (3, 2))
        self.assertEqual(deployment.context["summary"]["employees"], live["active_count"])
        self.assertContains(deployment, '<span class="tile-label">Active employees</span>', html=True)
        self.assertNotContains(deployment, "Total employees")

    def test_the_total_does_not_move_when_the_table_is_searched(self):
        response = self.client.get(reverse("deployment"), {"q": "ona"})
        self.assertEqual(response.context["summary"]["employees"], 2)
        self.assertEqual(response.context["summary"]["monitoring_active"], 1)
