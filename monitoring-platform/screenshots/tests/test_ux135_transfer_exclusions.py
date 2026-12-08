"""UX-135: a person who transfers out must not stay on the old organization's screenshot exclusions."""
from django.core.cache import cache
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from accounts.transfers import start_transfer
from audit.models import AuditLog
from screenshots.models import ScreenshotExclusion
from workforce.lifecycle import complete_transfer
from workforce.models import Team


class TransferExclusionTests(TestCase):
    def setUp(self):
        cache.clear()  # transfer codes are rate limited per person
        self.old = make_org("Old Org")
        self.new = make_org("New Org")
        self.admin = make_user("admin@old.test", Role.ADMIN, self.old)
        self.mover = make_user("mover@old.test", Role.EMPLOYEE, self.old, "Mona Mover")
        self.stayer = make_user("stayer@old.test", Role.EMPLOYEE, self.old, "Stan Stayer")
        team = Team.objects.create(organization=self.old, name="Support")
        self.mine = ScreenshotExclusion.objects.create(organization=self.old, user=self.mover)
        self.other_person = ScreenshotExclusion.objects.create(organization=self.old, user=self.stayer)
        self.team = ScreenshotExclusion.objects.create(organization=self.old, team=team)
        # A row for the mover in another organization is not the old organization's to remove.
        self.elsewhere = ScreenshotExclusion.objects.create(organization=self.new, user=self.mover)

    def transfer(self, code=None):
        _, real_code = start_transfer(make_super_admin(), self.mover.email, self.new)
        return complete_transfer(RequestFactory().post("/"), self.mover.email, code or real_code)

    def test_only_the_movers_exclusion_in_the_old_organization_goes(self):
        _, error = self.transfer()
        self.assertEqual(error, "")
        left = set(ScreenshotExclusion.objects.values_list("pk", flat=True))
        self.assertEqual(left, {self.other_person.pk, self.team.pk, self.elsewhere.pk})

    def test_the_removal_is_audited_in_the_old_organization(self):
        self.transfer()
        entry = AuditLog.objects.get(action="screenshot_exclusion.removed")
        self.assertEqual((entry.organization, entry.detail), (self.old, f"exclusion {self.mine.pk}"))

    def test_the_old_admins_exclusion_page_no_longer_names_the_person(self):
        self.transfer()
        self.mover.full_name = "Mona Renamed"
        self.mover.save(update_fields=["full_name"])
        self.client.force_login(self.admin)
        page = self.client.get(reverse("screenshot_exclusions"))
        self.assertContains(page, "Stan Stayer")
        self.assertNotContains(page, "Mona Renamed")

    def test_a_wrong_code_removes_nothing(self):
        _, error = self.transfer(code="000000x")
        self.assertNotEqual(error, "")
        self.assertTrue(ScreenshotExclusion.objects.filter(pk=self.mine.pk).exists())
        self.assertFalse(AuditLog.objects.filter(action="screenshot_exclusion.removed").exists())
