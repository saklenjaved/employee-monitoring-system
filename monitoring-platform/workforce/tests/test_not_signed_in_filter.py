"""UX-59: People filtered to "Not signed in yet" lists exactly the employees the dashboard row counts."""
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from devices.tests.test_error_pc_list_attacks import Base


class NotSignedInFilterTests(Base):
    def setUp(self):
        self.person("Nina Never")
        self.person("Noah Never")
        self.sign_in(self.person("Sam Signedin"))
        self.person("Mona Manager", Role.MANAGER)  # never signed in, but not an Employee
        gone = self.person("Gus Gone")  # never signed in, but deactivated
        User.objects.filter(pk=gone.pk).update(is_active=False)
        self.person("Zed Theirs", organization=self.org_b)

    def sign_in(self, user):
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())

    def listed(self, **params):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("person_list"), {"sign_in": "never", **params})
        self.assertEqual(response.status_code, 200)
        return response, sorted(person.full_name for person in response.context["listing"]["page"])

    def test_lists_only_active_employees_of_this_organization_who_never_signed_in(self):
        _, names = self.listed()
        self.assertEqual(names, ["Nina Never", "Noah Never"])

    def test_the_list_matches_the_figure_on_the_dashboard_row(self):
        self.assertContains(self.dashboard(), "2 employees activated their accounts but have never signed in")

    def test_the_filter_is_shown_as_selected_so_the_admin_can_see_and_clear_it(self):
        response, _ = self.listed()
        self.assertContains(response, '<option value="never" selected>Activated, never signed in</option>', html=True)

    def test_search_and_other_filters_only_narrow_the_list(self):
        self.assertEqual(self.listed(q="Noah")[1], ["Noah Never"])
        self.assertEqual(self.listed(q="Zed")[1], [])
        self.assertEqual(self.listed(role=Role.MANAGER)[1], [])

    def test_a_client_sent_organization_is_ignored(self):
        _, names = self.listed(organization=self.org_b.pk, organization_id=self.org_b.pk)
        self.assertEqual(names, ["Nina Never", "Noah Never"])

    def test_an_unknown_value_falls_back_to_the_whole_list_of_this_organization(self):
        _, names = self.listed(sign_in="NEVER' OR 1=1")
        self.assertIn("Sam Signedin", names)
        self.assertNotIn("Zed Theirs", names)

    def test_a_person_leaves_the_list_once_they_sign_in(self):
        self.sign_in(User.objects.get(full_name="Nina Never"))
        self.assertEqual(self.listed()[1], ["Noah Never"])

    def test_manager_and_employee_cannot_open_the_filtered_list(self):
        for name in ("Mona Manager", "Sam Signedin"):
            with self.subTest(user=name):
                self.client.force_login(User.objects.get(full_name=name))
                response = self.client.get(reverse("person_list"), {"sign_in": "never"})
                self.assertIn(response.status_code, (403, 404))


class SignInFilterFunctionTests(Base):
    """The filter function itself must never narrow or widen the rows for a value it does not know."""

    def test_an_unknown_value_returns_the_rows_unchanged(self):
        from workforce.services import people_for
        from workforce.views import _filter_sign_in

        self.person("Nina Never")
        rows = people_for(self.admin_a)
        self.assertEqual(list(_filter_sign_in(rows, "whatever")), list(rows))
        self.assertEqual(_filter_sign_in(rows, "pending").count(), 0)
        self.assertEqual(_filter_sign_in(rows, "never").count(), 1)
