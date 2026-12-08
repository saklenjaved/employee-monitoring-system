"""UX-103: the Admin dashboard's "employees with no connected PC" link must open a list with the same people as the count."""
import secrets
from datetime import timedelta

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from analytics.services import employees_to_connect
from devices.models import Device


def make_device(user, last_seen=None, active=True):
    return Device.objects.create(
        organization=user.organization,
        user=user,
        name="Test PC",
        os_version="Windows 11",
        agent_version="0.1.0",
        credential_hash=secrets.token_hex(32),
        credential_expires_at=timezone.now() + timedelta(days=30),
        last_seen_at=last_seen,
        is_active=active,
    )


class NotConnectedFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.manager_a = make_user("m@a.test", Role.MANAGER, cls.org_a)
        cls.no_pc = make_user("nopc@a.test", Role.EMPLOYEE, cls.org_a, "Zed NoPc")
        cls.offline_pc = make_user("offline@a.test", Role.EMPLOYEE, cls.org_a, "Yara Offline")
        cls.revoked_pc = make_user("revoked@a.test", Role.EMPLOYEE, cls.org_a, "Xavi Revoked")
        cls.connected = make_user("connected@a.test", Role.EMPLOYEE, cls.org_a, "Wes Connected")
        cls.old_and_new = make_user("oldnew@a.test", Role.EMPLOYEE, cls.org_a, "Vic OldAndNew")
        cls.inactive = make_user("inactive@a.test", Role.EMPLOYEE, cls.org_a, "Uma Inactive")
        cls.other_org = make_user("other@b.test", Role.EMPLOYEE, cls.org_b, "Tom OtherOrg")
        long_ago = timezone.now() - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS + 600)
        make_device(cls.offline_pc, last_seen=long_ago)
        make_device(cls.revoked_pc, last_seen=timezone.now(), active=False)
        make_device(cls.connected, last_seen=timezone.now())
        make_device(cls.old_and_new, last_seen=long_ago)
        make_device(cls.old_and_new, last_seen=timezone.now())
        make_device(cls.other_org, last_seen=None)
        User.objects.filter(pk=cls.inactive.pk).update(is_active=False)

    def page(self, query=""):
        self.client.force_login(self.admin_a)
        return self.client.get(reverse("person_list") + query)

    def test_the_dashboard_link_opens_the_list_it_counts(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertContains(response, reverse("person_list") + "?connection=not_connected")

    def test_the_filter_shows_exactly_the_people_the_count_includes(self):
        result = employees_to_connect(self.admin_a)
        response = self.page("?connection=not_connected")
        self.assertEqual(response.status_code, 200)
        for name in ("Zed NoPc", "Yara Offline", "Xavi Revoked"):
            self.assertContains(response, name)
        self.assertEqual(result["count"], 3)

    def test_people_with_a_recent_pc_or_another_org_or_inactive_are_not_listed(self):
        response = self.page("?connection=not_connected")
        for name in ("Wes Connected", "Vic OldAndNew", "Uma Inactive", "Tom OtherOrg"):
            self.assertNotContains(response, name)

    def test_a_person_with_an_old_pc_and_a_recent_pc_counts_as_connected(self):
        self.assertNotIn(self.old_and_new.pk, [person.pk for person in employees_to_connect(self.admin_a)["people"]])

    def test_the_filter_combines_with_search(self):
        response = self.page("?connection=not_connected&q=yara")
        self.assertContains(response, "Yara Offline")
        self.assertNotContains(response, "Zed NoPc")

    def test_the_pc_stage_filters_on_the_deployment_table_still_work(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("deployment") + "?connection=offline")
        self.assertContains(response, "Yara Offline")
        self.assertNotContains(response, "Zed NoPc")

    def test_a_manager_cannot_open_the_people_list_filter(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("person_list") + "?connection=not_connected")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "Zed NoPc", status_code=response.status_code)
