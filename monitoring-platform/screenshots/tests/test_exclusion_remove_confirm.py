"""UX-95: removing a screenshot exclusion asks first, and the question names who is affected."""
import re

from django.urls import reverse

from accounts.models import Role

from screenshots import services
from screenshots.models import ScreenshotExclusion
from screenshots.tests.test_pages import ScreenshotPageTestCase


class ExclusionRemoveConfirmTests(ScreenshotPageTestCase):
    def page(self):
        self.client.force_login(self.admin_a)
        return self.client.get(reverse("screenshot_exclusions"))

    def remove_forms(self):
        """The opening tag of every remove form on the page, by exclusion ID."""
        html = self.page().content.decode()
        tags = re.findall(r'<form method="post" action="[^"]*/exclusions/(\d+)/remove/"([^>]*)>', html)
        return {int(pk): attributes for pk, attributes in tags}

    def test_every_remove_form_asks_and_names_only_its_own_person_or_team(self):
        person = services.add_exclusion(self.admin_a, self.org_a, user=self.e1)
        team = services.add_exclusion(self.admin_a, self.org_a, team=self.team2)
        forms = self.remove_forms()
        self.assertEqual(set(forms), {person.pk, team.pk})
        for attributes in forms.values():
            self.assertIn('data-confirm-title="Remove this exclusion?"', attributes)
            self.assertIn('data-confirm-label="Remove exclusion"', attributes)
            self.assertIn("data-confirm-danger", attributes)
        self.assertIn("Screenshots can be taken of Erin One again", forms[person.pk])
        self.assertNotIn("Sales", forms[person.pk])
        self.assertIn("members of the team Sales again", forms[team.pk])
        self.assertNotIn("Erin One", forms[team.pk])

    def test_a_name_with_quotes_cannot_break_out_of_the_question(self):
        self.team1.name = '"><script>alert(1)</script>'
        self.team1.save()
        services.add_exclusion(self.admin_a, self.org_a, team=self.team1)
        response = self.page()
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&quot;&gt;&lt;script&gt;")

    def test_another_organizations_exclusion_is_never_named_and_cannot_be_removed(self):
        other = services.add_exclusion(self.admin_b, self.org_b, user=self.e_b)
        self.assertNotContains(self.page(), "Bea Secret")
        response = self.client.post(reverse("screenshot_exclusion_remove", args=[other.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(ScreenshotExclusion.objects.filter(pk=other.pk).exists())

    def test_the_form_still_removes_the_exclusion_without_javascript(self):
        exclusion = services.add_exclusion(self.admin_a, self.org_a, user=self.e1)
        self.client.force_login(self.admin_a)
        self.client.post(reverse("screenshot_exclusion_remove", args=[exclusion.pk]))
        self.assertFalse(ScreenshotExclusion.objects.filter(pk=exclusion.pk).exists())

    def test_a_person_who_is_no_longer_an_employee_gets_no_promise_of_an_undo(self):
        exclusion = services.add_exclusion(self.admin_a, self.org_a, user=self.e1)
        self.e1.role = Role.MANAGER
        self.e1.save()
        question = self.remove_forms()[exclusion.pk]
        self.assertIn("Erin One is no longer an Employee in your organization", question)
        self.assertIn("cannot add this exclusion back", question)
        self.assertNotIn("You can add the exclusion back", question)
