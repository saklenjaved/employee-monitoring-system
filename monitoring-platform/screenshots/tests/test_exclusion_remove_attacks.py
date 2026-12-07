"""UX-95 attacks: the remove route behind the new question, and whether the question is true."""
from html.parser import HTMLParser

from django.test import Client
from django.urls import reverse

from accounts import transfers
from accounts.models import Role
from accounts.services import open_invitation
from accounts.tests.factories import make_user
from audit.models import AuditLog
from screenshots import services
from screenshots.forms import ExclusionForm
from screenshots.models import ScreenshotExclusion
from screenshots.tests.test_pages import ScreenshotPageTestCase
from workforce.lifecycle import remove_person
from workforce.models import Team, UserTeam


class _ConfirmForms(HTMLParser):
    """The attributes of every remove form, decoded as the browser (and so the dialog) reads them."""

    def __init__(self):
        super().__init__()
        self.forms = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        action = attributes.get("action") or ""
        if tag == "form" and action.endswith("/remove/"):
            self.forms[int(action.rstrip("/").split("/")[-2])] = attributes


class RemoveTestCase(ScreenshotPageTestCase):
    def exclude(self, **target):
        return services.add_exclusion(self.admin_a, self.org_a, **target)

    def url(self, exclusion):
        return reverse("screenshot_exclusion_remove", args=[exclusion.pk])

    def removals(self):
        return AuditLog.objects.filter(action="screenshot_exclusion.removed")

    def exists(self, exclusion):
        return ScreenshotExclusion.objects.filter(pk=exclusion.pk).exists()

    def questions(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("screenshot_exclusions"))
        self.assertEqual(response.status_code, 200)
        parser = _ConfirmForms()
        parser.feed(response.content.decode())
        return parser.forms

    def assert_untouched(self, exclusion):
        self.assertTrue(self.exists(exclusion))
        self.assertEqual(self.removals().count(), 0)


class RemoveRouteRefusalTests(RemoveTestCase):
    def test_manager_employee_and_super_admin_cannot_remove_and_nothing_is_audited(self):
        exclusion = self.exclude(user=self.e1)
        for who in (self.manager1, self.e1, self.super_admin):
            self.client.force_login(who)
            self.assertEqual(self.client.post(self.url(exclusion)).status_code, 403, who.email)
        self.assert_untouched(exclusion)

    def test_manager_employee_and_super_admin_are_not_shown_the_excluded_names(self):
        self.exclude(user=self.e3)
        for who in (self.manager1, self.e1, self.super_admin):
            self.client.force_login(who)
            response = self.client.get(reverse("screenshot_exclusions"))
            self.assertNotContains(response, "Eve Three", status_code=403)

    def test_anonymous_post_goes_to_sign_in_and_removes_nothing(self):
        exclusion = self.exclude(user=self.e1)
        response = self.client.post(self.url(exclusion))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response["Location"])
        self.assert_untouched(exclusion)

    def test_admin_deactivated_after_signing_in_cannot_remove(self):
        exclusion = self.exclude(user=self.e1)
        self.client.force_login(self.admin_a)
        self.admin_a.is_active = False
        self.admin_a.save(update_fields=["is_active"])
        response = self.client.post(self.url(exclusion))
        self.assertEqual(response.status_code, 302)
        self.assert_untouched(exclusion)

    def test_admin_of_a_deactivated_organization_cannot_remove(self):
        exclusion = self.exclude(user=self.e1)
        self.client.force_login(self.admin_a)
        self.org_a.is_active = False
        self.org_a.save(update_fields=["is_active"])
        response = self.client.post(self.url(exclusion))
        self.assertEqual(response.status_code, 302)
        self.assert_untouched(exclusion)

    def test_other_organization_admin_gets_404_even_when_claiming_this_organization(self):
        exclusion = self.exclude(team=self.team1)
        self.client.force_login(self.admin_b)
        url = f"{self.url(exclusion)}?organization_id={self.org_a.pk}"
        response = self.client.post(url, {"organization_id": self.org_a.pk})
        self.assertEqual(response.status_code, 404)
        self.assert_untouched(exclusion)

    def test_get_and_head_never_remove(self):
        exclusion = self.exclude(user=self.e1)
        self.client.force_login(self.admin_a)
        self.assertEqual(self.client.get(self.url(exclusion)).status_code, 405)
        self.assertEqual(self.client.head(self.url(exclusion)).status_code, 405)
        self.assert_untouched(exclusion)

    def test_post_without_a_csrf_token_removes_nothing(self):
        exclusion = self.exclude(user=self.e1)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin_a)
        self.assertEqual(client.post(self.url(exclusion)).status_code, 403)
        self.assert_untouched(exclusion)

    def test_the_token_on_the_page_lets_the_confirmed_post_through(self):
        exclusion = self.exclude(user=self.e1)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin_a)
        page = client.get(reverse("screenshot_exclusions"))
        response = client.post(self.url(exclusion), {"csrfmiddlewaretoken": str(page.context["csrf_token"])})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(self.exists(exclusion))


class RemoveAuditAndRepeatTests(RemoveTestCase):
    def test_one_removal_writes_one_entry_with_actor_organization_and_record_and_no_name(self):
        exclusion = self.exclude(user=self.e1)
        self.client.force_login(self.admin_a)
        self.client.post(self.url(exclusion))
        entry = self.removals().get()
        self.assertEqual((entry.actor, entry.organization), (self.admin_a, self.org_a))
        self.assertEqual(entry.detail, f"exclusion {exclusion.pk}")

    def test_posting_the_same_removal_again_is_404_with_no_second_entry(self):
        exclusion = self.exclude(user=self.e1)
        self.client.force_login(self.admin_a)
        url = self.url(exclusion)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertEqual(self.removals().count(), 1)

    def test_two_requests_that_both_found_the_row_record_only_one_removal(self):
        # What two overlapping POSTs do: each view has looked the row up before either one deletes it.
        exclusion = self.exclude(user=self.e1)
        first = ScreenshotExclusion.objects.get(pk=exclusion.pk)
        second = ScreenshotExclusion.objects.get(pk=exclusion.pk)
        services.remove_exclusion(self.admin_a, first)
        services.remove_exclusion(self.admin_a, second)
        self.assertEqual(self.removals().count(), 1)


class RemoveQuestionNamesTests(RemoveTestCase):
    def test_odd_and_very_long_names_reach_the_dialog_exactly(self):
        names = ['Ann "AJ" O\'Brien & <Co>', "Zoë 王小明 \U0001F600", "W" * 200, "&quot; onmouseover=alert(1) x=&quot;"]
        expected = {}
        for index, name in enumerate(names):
            person = make_user(f"odd{index}@a.test", Role.EMPLOYEE, self.org_a, name)
            expected[self.exclude(user=person).pk] = name
        forms = self.questions()
        for pk, name in expected.items():
            self.assertTrue(forms[pk]["data-confirm"].startswith(f"Screenshots can be taken of {name} again, "), name)
            self.assertNotIn("onmouseover", forms[pk])

    def test_a_team_name_with_markup_reaches_the_dialog_exactly(self):
        team = Team.objects.create(organization=self.org_a, name='R&D "<b>"')
        pk = self.exclude(team=team).pk
        self.assertIn('members of the team R&D "<b>" again', self.questions()[pk]["data-confirm"])

    def test_an_empty_team_is_still_named_and_removable(self):
        team = Team.objects.create(organization=self.org_a, name="Nobody Yet")
        exclusion = self.exclude(team=team)
        self.assertIn("team Nobody Yet", self.questions()[exclusion.pk]["data-confirm"])
        self.client.post(self.url(exclusion))
        self.assertFalse(self.exists(exclusion))


class RemoveQuestionIsTrueTests(RemoveTestCase):
    """The question says what happens next. Each case checks the sentence against what the server then does."""

    def test_person_also_covered_by_a_team_exclusion_stays_excluded_and_the_question_allows_for_it(self):
        person = self.exclude(user=self.e1)
        self.exclude(team=self.team1)
        self.assertIn("no other exclusion applies", self.questions()[person.pk]["data-confirm"])
        self.client.post(self.url(person))
        self.assertEqual(services.agent_screenshot_policy(self.d1), {"enabled": False})

    def test_team_removal_leaves_a_separately_excluded_member_excluded(self):
        team = self.exclude(team=self.team1)
        self.exclude(user=self.e1)
        UserTeam.objects.create(organization=self.org_a, team=self.team1, user=self.e3)
        self.assertIn("no other exclusion applies", self.questions()[team.pk]["data-confirm"])
        self.client.post(self.url(team))
        self.assertEqual(services.agent_screenshot_policy(self.d1), {"enabled": False})
        self.assertTrue(services.agent_screenshot_policy(self.d3)["enabled"])

    def test_with_screenshots_off_the_question_does_not_promise_capture(self):
        services.update_policy(self.admin_a, self.org_a, {"enabled": False})
        exclusion = self.exclude(user=self.e1)
        self.assertIn("if screenshots are turned on", self.questions()[exclusion.pk]["data-confirm"])
        self.client.post(self.url(exclusion))
        self.assertEqual(services.agent_screenshot_policy(self.d1), {"enabled": False})

    def assert_the_undo_promise_is_kept(self, exclusion, person):
        """If the question says the exclusion can be added back, the add form must accept the person."""
        question = self.questions()[exclusion.pk]["data-confirm"]
        form = ExclusionForm(self.org_a, {"employee": person.pk})
        if "You can add the exclusion back" in question:
            self.assertTrue(form.is_valid(), f"the dialog promises an undo the add form refuses: {form.errors}")

    def test_undo_promise_for_a_removed_person(self):
        exclusion = self.exclude(user=self.e1)
        remove_person(self.admin_a, self.e1)
        self.assert_the_undo_promise_is_kept(exclusion, self.e1)

    def test_undo_promise_for_a_person_invited_back_as_a_manager(self):
        exclusion = self.exclude(user=self.e1)
        remove_person(self.admin_a, self.e1)
        open_invitation(self.admin_a, self.org_a, self.e1.email, "Erin One", Role.MANAGER)
        self.assert_the_undo_promise_is_kept(exclusion, self.e1)

    def test_undo_promise_for_a_person_who_transferred_to_another_organization(self):
        exclusion = self.exclude(user=self.e1)
        transfer, _code = transfers.start_transfer(self.super_admin, self.e1.email, self.org_b)
        self.assertIsNotNone(transfers.finish_transfer(transfer))
        self.assert_the_undo_promise_is_kept(exclusion, self.e1)
