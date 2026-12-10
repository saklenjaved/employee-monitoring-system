"""The Super Admin dashboard shows what needs attention, not a copy of other pages."""
import uuid
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Membership, MembershipStatus, Role, User
from accounts.tests.factories import make_membership
from analytics import services
from analytics.models import SummaryRun
from analytics.tests.helpers import make_device
from organizations.models import Organization

PASSWORD = "a-long-test-password-1"


def make_org(name, with_admin=True, employees=1):
    org = Organization.objects.create(name=name)
    if with_admin:
        admin = User.objects.create_user(
            email=f"admin-{uuid.uuid4().hex[:6]}@t.test", password=PASSWORD, full_name="Admin", role=Role.ADMIN, organization=org
        )
        make_membership(admin)
    for number in range(employees):
        User.objects.create_user(
            email=f"e{number}-{uuid.uuid4().hex[:6]}@t.test", password=PASSWORD, full_name="E", role=Role.EMPLOYEE, organization=org
        )
    return org


def reasons_for(report, org):
    for item in report["attention"]:
        if item["organization"].pk == org.pk:
            return item["reasons"]
    return None


class AttentionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.super_admin = User.objects.create_superuser(email="s@p.test", password=PASSWORD, full_name="S")

    def report(self):
        return services.platform_report(self.super_admin)

    def test_an_organization_with_no_active_admin_is_listed(self):
        org = make_org("No Admin Co", with_admin=False, employees=0)
        self.assertIn("No active Admin", reasons_for(self.report(), org))

    def test_a_healthy_organization_is_not_listed(self):
        org = make_org("Healthy Co")
        employee = User.objects.filter(organization=org, role=Role.EMPLOYEE).first()
        device = make_device(employee)
        device.last_seen_at = timezone.now()
        device.save()
        self.assertIsNone(reasons_for(self.report(), org))

    def test_employees_without_any_pc_is_a_reason(self):
        org = make_org("No PC Co")
        self.assertIn("No PC connected", reasons_for(self.report(), org))

    def test_pcs_that_are_all_offline_is_a_reason_with_the_count(self):
        org = make_org("Offline Co")
        employee = User.objects.filter(organization=org, role=Role.EMPLOYEE).first()
        make_device(employee)
        make_device(employee, "second")
        self.assertIn("No PC online (0 of 2)", reasons_for(self.report(), org))

    def test_deactivated_organizations_are_never_listed(self):
        org = make_org("Closed Co", with_admin=False)
        org.is_active = False
        org.save()
        self.assertIsNone(reasons_for(self.report(), org))

    def _pending_admin(self, org, days_old):
        user = User.objects.create_user(
            email=f"p{days_old}-{uuid.uuid4().hex[:5]}@t.test", password=PASSWORD, full_name="P", role=Role.ADMIN,
            organization=org, is_active=False,
        )
        Membership.objects.create(user=user, organization=org, role=Role.ADMIN, status=MembershipStatus.PENDING)
        # The age of an invitation is the age of the membership, not of the account.
        Membership.objects.filter(user=user).update(created_at=timezone.now() - timedelta(days=days_old))

    def test_an_invitation_is_flagged_only_after_three_days(self):
        fresh, old = make_org("Fresh Co"), make_org("Old Co")
        for org in (fresh, old):  # both have an active Admin already, so only the invitation age differs
            employee = User.objects.filter(organization=org, role=Role.EMPLOYEE).first()
            device = make_device(employee)
            device.last_seen_at = timezone.now()
            device.save()
        self._pending_admin(fresh, 2)
        self._pending_admin(old, 5)
        report = self.report()
        self.assertIsNone(reasons_for(report, fresh))
        self.assertIn("Invitation not accepted for 5 days", reasons_for(report, old))

    def test_worst_organizations_come_first(self):
        mild = make_org("Aaa Mild")  # one reason: no PC
        bad = make_org("Zzz Bad", with_admin=False)  # two reasons
        order = [item["organization"].name for item in self.report()["attention"]]
        self.assertLess(order.index("Zzz Bad"), order.index("Aaa Mild"))
        self.assertIsNotNone(mild)
        self.assertIsNotNone(bad)

    def test_page_shows_all_clear_when_nothing_needs_attention(self):
        self.client.force_login(self.super_admin)
        org = make_org("Calm Co")
        employee = User.objects.filter(organization=org, role=Role.EMPLOYEE).first()
        device = make_device(employee)
        device.last_seen_at = timezone.now()
        device.save()
        SummaryRun.objects.create(pk=1, started_at=timezone.now())  # totals are current
        html = self.client.get(reverse("dashboard_platform")).content.decode()
        self.assertIn("All clear", html)
        self.assertNotIn("Calm Co", html)

    def test_page_has_no_copy_of_other_pages(self):
        self.client.force_login(self.super_admin)
        make_org("Some Co", with_admin=False)
        html = self.client.get(reverse("dashboard_platform")).content.decode()
        for repeated in ("Manage organizations", "Manage Admins", "Admins across all organizations", "Recent administrative activity"):
            self.assertNotIn(repeated, html)
        self.assertIn("Needs attention", html)
        self.assertIn(reverse("organization_detail", args=[Organization.objects.get(name="Some Co").pk]), html)

    def test_page_with_no_organizations_offers_the_first_action(self):
        self.client.force_login(self.super_admin)
        html = self.client.get(reverse("dashboard_platform")).content.decode()
        self.assertIn(reverse("organization_create"), html)
        self.assertIn("No organizations yet", html)
