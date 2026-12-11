"""A7 attacks: tampered confirm posts, tenant crossing, partial failure, limits, audit."""
from unittest import mock

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase
from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog
from workforce.bulk import check_rows, invite_rows, read_rows
from workforce.forms import TeamForm
from workforce.models import Team, UserTeam


class BulkInviteAttackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.employee = make_user("e@a.test", Role.EMPLOYEE, cls.org)
        cls.foreign = make_user("known@b.test", Role.EMPLOYEE, cls.other_org, "Other Org Name")
        cls.team = Team.objects.create(organization=cls.org, name="Support")
        cls.foreign_team = Team.objects.create(organization=cls.other_org, name="Secret")

    def setUp(self):
        self.client.force_login(self.admin)

    def post(self, text="", action="invite", **extra):
        return self.client.post(reverse("person_bulk"), {"action": action, "rows": text, **extra})

    def new_users(self):
        return sorted(User.objects.filter(email__endswith="@new.test").values_list("email", flat=True))

    def test_twenty_rows_two_bad_make_eighteen_audited_invitations_and_emails(self):
        rows = [f"p{i}@new.test,Person {i}" for i in range(18)] + ["not-an-email", "boss@new.test,Boss,admin"]
        response = self.post("email,name,role\n" + "\n".join(rows))
        self.assertEqual((len(response.context["invited"]), len(response.context["refused"])), (18, 2))
        entries = AuditLog.objects.filter(action="membership.invited")
        self.assertEqual(entries.count(), 18)
        self.assertEqual({(e.actor, e.organization) for e in entries}, {(self.admin, self.org)})
        self.assertEqual(len(mail.outbox), 18)

    def test_preview_sends_no_mail_and_writes_no_audit(self):
        self.post("a@new.test,Ann", action="preview")
        self.assertEqual(self.new_users(), [])
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(AuditLog.objects.filter(action="membership.invited").exists())

    def test_a_tampered_confirm_with_a_foreign_team_and_organization_id_invites_nobody_there(self):
        self.post("a@new.test,Ann,employee,Secret", organization_id=self.other_org.pk, organization=self.other_org.pk)
        self.assertEqual(self.new_users(), [])
        self.assertFalse(UserTeam.objects.filter(team=self.foreign_team).exists())

    def test_organization_id_in_the_post_does_not_move_the_invitation(self):
        self.post("a@new.test,Ann", organization_id=self.other_org.pk)
        self.assertEqual(User.objects.get(email="a@new.test").organization, self.org)

    def test_super_admin_role_and_super_admin_email_are_refused(self):
        make_super_admin("root@new.test")
        response = self.post("root@new.test,Root\nx@new.test,X,super_admin\ny@new.test,Y,SUPER ADMIN")
        self.assertEqual(len(response.context["invited"]), 0)
        self.assertEqual(self.new_users(), ["root@new.test"])

    def test_an_email_from_another_organization_is_invited_without_revealing_or_touching_it(self):
        response = self.post("known@b.test", action="preview")
        self.assertNotContains(response, "Other Org Name")
        self.assertEqual(response.context["ready"], 1)
        self.post("known@b.test")
        self.foreign.refresh_from_db()
        self.assertEqual((self.foreign.organization, self.foreign.is_active), (self.other_org, True))

    def test_manager_employee_and_anonymous_cannot_invite(self):
        for user in (self.manager, self.employee):
            self.client.force_login(user)
            self.assertEqual(self.post("a@new.test").status_code, 403)
        self.client.logout()
        self.assertEqual(self.post("a@new.test").status_code, 302)
        self.assertEqual(self.new_users(), [])

    def test_one_hundred_rows_are_accepted_and_one_hundred_and_one_invite_nobody(self):
        rows = [f"p{i}@new.test" for i in range(101)]
        self.post("\n".join(rows))
        self.assertEqual(self.new_users(), [])
        response = self.post("email\n" + "\n".join(rows[:100]), action="preview")
        self.assertEqual(response.context["ready"], 100)

    def test_a_mail_failure_for_one_person_still_invites_the_rest_and_says_who(self):
        from django.core.mail import send_mail as real_send

        def flaky(subject, body, sender, recipients):
            if recipients == ["a@new.test"]:
                raise OSError("smtp down")
            return real_send(subject, body, sender, recipients)

        with mock.patch("accounts.services.send_mail", flaky), self.assertLogs("accounts.services"):
            response = self.post("a@new.test\nb@new.test")
        self.assertEqual(self.new_users(), ["a@new.test", "b@new.test"])
        self.assertEqual([row["email"] for row in response.context["not_emailed"]], ["a@new.test"])

    def test_one_stray_tab_in_a_comma_list_does_not_spoil_the_good_rows(self):
        # One bad cell must cost at most its own row, never the whole list.
        response = self.post("a@new.test,Ann\nb@new.test,Bob\nc@new.test,Carl\tJones", action="preview")
        self.assertGreaterEqual(response.context["ready"], 2)

    def test_editing_a_team_later_keeps_the_invited_person_in_it(self):
        self.post("a@new.test,Ann,employee,support")
        invited = User.objects.get(email="a@new.test")
        form = TeamForm(self.org, team=self.team)
        self.assertIn(invited, form.fields["employees"].queryset)
        self.assertTrue(UserTeam.objects.filter(team=self.team, user=invited, organization=self.org).exists())

    def test_an_oversized_file_invites_nobody(self):
        upload = SimpleUploadedFile("p.csv", b"a@new.test\n" + b" " * (100 * 1024))
        response = self.post(file=upload)
        self.assertEqual(self.new_users(), [])
        self.assertContains(response, "too large")

    def test_a_person_added_between_the_check_and_the_invite_is_refused_and_the_rest_go_on(self):
        # Two Admins (or a double click) can both pass the check before either one saves.
        checked = check_rows(self.org, read_rows("a@new.test\nb@new.test"))
        self.post("a@new.test")
        request = RequestFactory().post("/", secure=True)
        invited, refused, _ = invite_rows(self.admin, self.org, checked, request)
        self.assertEqual([row["email"] for row in invited], ["b@new.test"])
        self.assertEqual([row["email"] for row in refused], ["a@new.test"])
        self.assertEqual(AuditLog.objects.filter(action="membership.invited").count(), 2)
