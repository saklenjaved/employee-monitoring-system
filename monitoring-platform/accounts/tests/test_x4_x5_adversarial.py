"""Attacks on X4 (branded 403/404/CSRF pages) and X5 (why the system signed someone out).

Written from the Acceptance lines in docs/todo.md.
"""
import re
from datetime import timedelta

from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.test import Client, TestCase, override_settings
from django.urls import include, path, reverse
from django.utils import timezone

from accounts.models import Membership, MembershipStatus, Role, User
from accounts.services import end_membership
from accounts.signout import MESSAGES
from accounts.tests.factories import PASSWORD, make_org, make_super_admin, make_user
from workforce.models import Department
from workforce.services import create_team, set_person_active


def _raise_forbidden(request):
    raise PermissionDenied("internal-detail-qq71 salary of bob@one.test")


def _raise_missing(request):
    raise Http404("internal-detail-qq71 row 42 of accounts_user")


# Used only by the tests that override ROOT_URLCONF: two views that fail with a telling message.
urlpatterns = [
    path("boom-403/", _raise_forbidden),
    path("boom-404/", _raise_missing),
    path("", include("config.urls")),
]

NEW_PASSWORD = "Another-long-test-password-2"


class Base(TestCase):
    def setUp(self):
        self.org = make_org("Org One")
        self.admin = make_user("admin@one.test", Role.ADMIN, self.org)
        self.manager = make_user("manager@one.test", Role.MANAGER, self.org)
        self.employee = make_user("worker@one.test", Role.EMPLOYEE, self.org)

    def sign_in(self, user, client=None):
        self.assertTrue((client or self.client).login(username=user.email, password=PASSWORD))

    def assert_message(self, response, expected):
        """The sign-in page (200) shows `expected` and neither of the other reasons."""
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        for key, text in MESSAGES.items():
            self.assertEqual(text in body, key == expected, f"message for {key!r}")


class SignOutThroughRealActionsTests(Base):
    """The same endings, but caused by the product's own services and pages."""

    def end_session_and_open_login(self):
        response = self.client.get(reverse("dashboard"), follow=True)
        self.assertEqual(response.redirect_chain[-1][0].split("?")[0], reverse("login"))
        return response

    def test_admin_deactivating_a_person_says_access_ended(self):
        self.sign_in(self.employee)
        set_person_active(self.admin, self.employee, False)
        self.assert_message(self.end_session_and_open_login(), "access")

    def test_removing_a_membership_says_access_ended(self):
        self.sign_in(self.employee)
        end_membership(Membership.objects.get(user=self.employee), "removed")
        self.assert_message(self.end_session_and_open_login(), "access")

    def test_password_changed_on_another_device_says_signed_out_there_and_nothing_here(self):
        other_device = Client()
        self.sign_in(self.employee)
        self.sign_in(self.employee, other_device)
        response = other_device.post(
            reverse("password_change"),
            {"old_password": PASSWORD, "new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
        )
        self.assertRedirects(response, reverse("password_change"), fetch_redirect_response=False)

        # The device that made the change stays signed in and is told nothing.
        self.assertEqual(other_device.get(reverse("profile")).status_code, 200)
        self.assertNotIn("signed_out_reason", other_device.session)
        # The other one is signed out and told why.
        self.assert_message(self.end_session_and_open_login(), "signed_out")

    def test_typing_the_sign_in_address_after_the_organization_is_deactivated(self):
        # The old session is still signed in, so /login/ bounces to the dashboard first.
        self.sign_in(self.employee)
        self.org.is_active = False
        self.org.save()
        response = self.client.get(reverse("login"), follow=True)
        self.assert_message(response, "organization")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_background_refresh_for_a_deactivated_organization_keeps_the_reason(self):
        self.sign_in(self.employee)
        self.org.is_active = False
        self.org.save()
        response = self.client.get(
            reverse("dashboard_me"),
            HTTP_HX_REQUEST="true",
            HTTP_SEC_FETCH_DEST="empty",
            HTTP_HX_CURRENT_URL="https://testserver/dashboard/me/",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"")
        self.assertIn(reverse("login"), response["HX-Redirect"])
        self.assert_message(self.client.get(response["HX-Redirect"], HTTP_SEC_FETCH_DEST="document"), "organization")

    def test_background_refresh_after_membership_ended_keeps_the_reason(self):
        self.sign_in(self.employee)
        Membership.objects.filter(user=self.employee).update(
            status=MembershipStatus.ENDED, end_reason="removed", ended_at=timezone.now()
        )
        response = self.client.get(reverse("dashboard_me"), HTTP_HX_REQUEST="true", HTTP_SEC_FETCH_DEST="empty")
        self.assertEqual(response["HX-Redirect"], reverse("login"))
        self.assert_message(self.client.get(response["HX-Redirect"]), "access")


class NoMessageTests(Base):
    def test_session_that_expired_with_time_shows_nothing_even_for_a_deactivated_account(self):
        self.sign_in(self.employee)
        Session.objects.filter(session_key=self.client.session.session_key).update(
            expire_date=timezone.now() - timedelta(seconds=1)
        )
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 302)
        self.assert_message(self.client.get(reverse("login")), None)

    def test_a_made_up_session_cookie_gets_no_message(self):
        self.client.cookies["sessionid"] = "0123456789abcdefghijklmnopqrstuv"
        self.assert_message(self.client.get(reverse("login")), None)

    def test_a_posted_field_cannot_choose_the_message(self):
        self.client.post(
            reverse("login"),
            {"username": "x@one.test", "password": "wrong", "signed_out_reason": "organization"},
        )
        self.assert_message(self.client.get(reverse("login")), None)

    def test_pressing_sign_out_in_a_deactivated_organization_shows_nothing_afterwards(self):
        self.sign_in(self.employee)
        self.client.post(reverse("logout"))
        self.org.is_active = False
        self.org.save()
        self.assert_message(self.client.get(reverse("login")), None)

    def test_the_message_does_not_follow_the_next_person_who_signs_in(self):
        self.sign_in(self.employee)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.client.get(reverse("profile"))  # reason kept, sign-in page not opened yet
        response = self.client.post(reverse("login"), {"username": self.admin.email, "password": PASSWORD})
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        self.client.post(reverse("logout"))
        self.assert_message(self.client.get(reverse("login")), None)


class ForbiddenPageTests(Base):
    def test_each_role_gets_a_button_that_leads_to_a_page_it_can_open(self):
        owner = make_super_admin()
        cases = [
            (self.employee, "person_list"),
            (self.manager, "person_create"),
            (self.admin, "dashboard_teams"),
            (owner, "person_list"),
        ]
        for user, forbidden in cases:
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get(reverse(forbidden))
                self.assertContains(response, "You cannot open this page", status_code=403)
                link = re.search(r'<a class="button" href="([^"]+)">Go to your dashboard</a>', response.content.decode())
                self.assertIsNotNone(link)
                self.assertEqual(self.client.get(link.group(1), follow=True).status_code, 200)

    @override_settings(ROOT_URLCONF=__name__)
    def test_exception_text_and_address_are_not_shown(self):
        for user in (self.employee, None):
            if user:
                self.client.force_login(user)
            else:
                self.client.logout()
            for address, status in (("/boom-403/", 403), ("/boom-404/", 404)):
                with self.subTest(address=address, signed_in=bool(user)):
                    response = self.client.get(address + "?q=typed-search-qq71")
                    body = response.content.decode()
                    self.assertEqual(response.status_code, status)
                    self.assertNotIn("qq71", body)
                    self.assertNotIn("bob@one.test", body)
                    self.assertNotIn(address.strip("/"), body)
                    self.assertIn("Go to your dashboard" if user else "Go to sign in", body)


class NotFoundPageTests(Base):
    def test_unknown_address_is_a_branded_404_for_every_role_without_echoing_it(self):
        owner = make_super_admin()
        for user in (owner, self.admin, self.manager, self.employee):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                response = self.client.get("/workforce/zz93-<script>alert(1)</script>/?next=zz93")
                self.assertContains(response, "Page not found", status_code=404)
                self.assertContains(response, "Go to your dashboard", status_code=404)
                self.assertNotContains(response, "zz93", status_code=404)

    def test_posting_to_an_unknown_address_is_a_404_not_a_server_error(self):
        self.client.force_login(self.admin)
        response = self.client.post("/no-such-page/", {"a": "b"})
        self.assertContains(response, "Page not found", status_code=404)

    def test_manager_sees_nothing_about_a_team_or_person_outside_their_scope(self):
        department = Department.objects.create(organization=self.org, name="Dept-zz93")
        stranger = make_user("zz93-stranger@one.test", Role.EMPLOYEE, self.org, full_name="Zed Stranger-zz93")
        team = create_team(self.admin, self.org, "Team-zz93", department, employees=[stranger])
        self.client.force_login(self.manager)
        for address in (
            reverse("dashboard_employee", args=[stranger.pk]),
            reverse("dashboard_team", args=[team.pk]),
        ):
            with self.subTest(address=address):
                response = self.client.get(address)
                self.assertContains(response, "Page not found", status_code=404)
                self.assertNotContains(response, "zz93", status_code=404)


class RejectedFormPageTests(Base):
    def test_signed_in_person_gets_the_dashboard_button_and_nothing_is_saved(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.employee)
        response = client.post(reverse("profile") + "?x=zz93", {"full_name": "Changed-zz93"})
        self.assertContains(response, "This form could not be sent", status_code=403)
        self.assertContains(response, "Go to your dashboard", status_code=403)
        self.assertNotContains(response, "Go to sign in", status_code=403)
        self.assertNotContains(response, "zz93", status_code=403)
        self.assertNotContains(response, "CSRF token", status_code=403)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.full_name, "worker@one.test")

    def test_visitor_with_a_wrong_token_sees_no_failure_reason(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse("login"), {"csrfmiddlewaretoken": "zz93", "username": "a@one.test"})
        self.assertContains(response, "This form could not be sent", status_code=403)
        self.assertContains(response, "Go to sign in", status_code=403)
        for technical in ("CSRF verification", "CSRF token", "incorrect length"):
            self.assertNotContains(response, technical, status_code=403)
        self.assertNotContains(response, "zz93", status_code=403)
