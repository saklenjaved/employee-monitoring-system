"""A7: invite many people at once."""
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from audit.models import AuditLog
from workforce.bulk import MAX_ROWS
from workforce.models import Department, EmployeeProfile, Team, UserTeam


class BulkInviteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.employee = make_user("e@a.test", Role.EMPLOYEE, cls.org)
        cls.team = Team.objects.create(organization=cls.org, name="Support")
        cls.department = Department.objects.create(organization=cls.org, name="Ops")
        Team.objects.create(organization=cls.other_org, name="Secret")
        Department.objects.create(organization=cls.other_org, name="Hidden")

    def setUp(self):
        self.client.force_login(self.admin)

    def post(self, action="invite", text="", **extra):
        return self.client.post(reverse("person_bulk"), {"action": action, "rows": text, **extra})

    def invited(self):
        return set(User.objects.filter(email__endswith="@new.test").values_list("email", flat=True))

    def test_twenty_rows_with_two_bad_invite_eighteen_and_report_two(self):
        rows = [f"p{n}@new.test,Person {n}" for n in range(18)] + ["not-an-email,Bad", "x@new.test,X,Boss"]
        response = self.post(text="email,name,role\n" + "\n".join(rows))
        self.assertContains(response, "Invited 18 people.")
        self.assertContains(response, "2 rows were not invited.")
        self.assertEqual(len(self.invited()), 18)
        self.assertEqual(len(mail.outbox), 18)
        self.assertEqual(AuditLog.objects.filter(action="membership.invited").count(), 18)

    def test_checking_the_list_creates_nothing(self):
        response = self.post("preview", "a@new.test,Ann")
        self.assertContains(response, "1 of 1 row can be invited")
        self.assertEqual((self.invited(), len(mail.outbox)), (set(), 0))

    def test_team_department_and_role_are_applied_and_audited(self):
        self.post(text="lead@new.test,Lee,Manager,support,OPS")
        user = User.objects.get(email="lead@new.test")
        self.assertEqual(user.role, Role.MANAGER)
        self.assertTrue(UserTeam.objects.filter(team=self.team, user=user).exists())
        self.assertEqual(EmployeeProfile.objects.get(user=user).department, self.department)
        self.assertTrue(AuditLog.objects.filter(action="team.updated", target_id=str(self.team.pk)).exists())

    def test_another_organizations_team_and_department_are_not_found(self):
        response = self.post(text="a@new.test,Ann,Employee,Secret,Hidden")
        self.assertContains(response, "There is no team called")
        self.assertContains(response, "There is no department called")
        self.assertEqual(self.invited(), set())

    def test_an_admin_or_super_admin_role_is_refused(self):
        self.post(text="a@new.test,A,Admin\nb@new.test,B,super_admin")
        self.assertEqual(self.invited(), set())

    def test_the_same_email_twice_is_invited_once(self):
        response = self.post(text="a@new.test,Ann\nA@new.test,Ann again")
        self.assertContains(response, "in the list twice")
        self.assertEqual(User.objects.filter(email="a@new.test").count(), 1)

    def test_pressing_invite_again_adds_nobody(self):
        self.post(text="a@new.test,Ann")
        response = self.post(text="a@new.test,Ann")
        self.assertContains(response, "Invited 0 people.")
        self.assertEqual(len(mail.outbox), 1)

    def test_pasted_spreadsheet_columns_and_a_name_with_a_comma(self):
        self.post(text='a@new.test\tSmith, Ann')
        self.assertEqual(User.objects.get(email="a@new.test").full_name, "Smith, Ann")

    def test_a_line_with_only_an_email_uses_it_for_the_name(self):
        self.post(text="jo.k@new.test")
        self.assertEqual(User.objects.get(email="jo.k@new.test").full_name, "jo.k")

    def test_a_csv_file_with_a_byte_order_mark(self):
        upload = SimpleUploadedFile("people.csv", "﻿email,name\r\na@new.test,Ann\r\n".encode("utf-8"))
        self.post(file=upload)
        self.assertEqual(self.invited(), {"a@new.test"})

    def test_unreadable_files_and_empty_or_huge_lists_are_explained(self):
        cases = [
            ({"file": SimpleUploadedFile("p.csv", b"\xff\xfe\x00")}, "UTF-8"),
            ({"file": SimpleUploadedFile("p.csv", b"a" * (101 * 1024))}, "too large"),
            ({"text": "  \n \n"}, "at least one email"),
            ({"text": "\n".join(f"p{n}@new.test" for n in range(MAX_ROWS + 1))}, "at most"),
        ]
        for data, expected in cases:
            self.assertContains(self.post(**data), expected)
        self.assertEqual(self.invited(), set())

    def test_pasted_html_is_shown_as_text(self):
        response = self.post("preview", "<script>x</script>@new.test,<b>n</b>")
        self.assertNotContains(response, "<b>n</b>")

    def test_only_an_admin_can_use_the_page(self):
        for user in (self.manager, self.employee):
            self.client.force_login(user)
            self.assertEqual(self.post(text="a@new.test").status_code, 403)
        self.assertEqual(self.invited(), set())
