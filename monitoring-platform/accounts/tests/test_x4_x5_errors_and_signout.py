"""X4: branded 403 and 404 pages. X5: the sign-in page says why the system signed someone out."""
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Membership, MembershipStatus, Role, User
from accounts.signout import MESSAGES
from organizations.models import Organization

PASSWORD = "Str0ng-test-pass!"


def make_person(organization, role, email):
    user = User.objects.create_user(email=email, password=PASSWORD, organization=organization, role=role)
    if organization is not None:
        Membership.objects.create(user=user, organization=organization, role=role, status=MembershipStatus.ACTIVE)
    return user


class Base(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Org One")
        self.admin = make_person(self.org, Role.ADMIN, "admin@one.test")
        self.employee = make_person(self.org, Role.EMPLOYEE, "worker@one.test")

    def login_page(self, client=None):
        return (client or self.client).get(reverse("login"))

    def assert_message(self, response, expected):
        """The page shows `expected` and none of the other two reasons."""
        for key, text in MESSAGES.items():
            if key == expected:
                self.assertContains(response, text)
            else:
                self.assertNotContains(response, text)

    def assert_no_message(self, response):
        self.assert_message(response, None)


class SignOutReasonTests(Base):
    def sign_in(self, user):
        self.assertTrue(self.client.login(username=user.email, password=PASSWORD))

    def drop_and_follow(self):
        response = self.client.get(reverse("profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])
        return self.client.get(response["Location"])

    def test_organization_deactivated(self):
        self.sign_in(self.employee)
        Organization.objects.filter(pk=self.org.pk).update(is_active=False)
        self.assert_message(self.drop_and_follow(), "organization")

    def test_organization_deactivated_wins_over_account_off(self):
        self.sign_in(self.employee)
        Organization.objects.filter(pk=self.org.pk).update(is_active=False)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.assert_message(self.drop_and_follow(), "organization")

    def test_account_turned_off(self):
        self.sign_in(self.employee)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.assert_message(self.drop_and_follow(), "access")

    def test_membership_ended_while_account_still_on(self):
        self.sign_in(self.employee)
        Membership.objects.filter(user=self.employee).update(status=MembershipStatus.ENDED, end_reason="removed", ended_at=timezone.now())
        self.assert_message(self.drop_and_follow(), "access")

    def test_account_deleted(self):
        self.sign_in(self.employee)
        Membership.objects.filter(user=self.employee).delete()
        User.objects.filter(pk=self.employee.pk).delete()
        self.assert_message(self.drop_and_follow(), "access")

    def test_password_changed_elsewhere(self):
        self.sign_in(self.employee)
        self.employee.set_password("An0ther-test-pass!")
        self.employee.save()
        self.assert_message(self.drop_and_follow(), "signed_out")

    def test_message_shows_once(self):
        self.sign_in(self.employee)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.drop_and_follow()
        self.assert_no_message(self.login_page())

    def test_the_old_session_does_not_come_back_when_the_account_is_turned_on_again(self):
        self.sign_in(self.employee)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.drop_and_follow()
        User.objects.filter(pk=self.employee.pk).update(is_active=True)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 302)

    def test_background_refresh_redirects_in_full_and_keeps_the_reason(self):
        self.sign_in(self.employee)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        response = self.client.get(reverse("profile"), HTTP_HX_REQUEST="true")
        self.assertEqual(response.status_code, 200)
        self.assertIn(reverse("login"), response["HX-Redirect"])
        self.assert_message(self.login_page(), "access")

    def test_signing_in_again_after_the_message_works(self):
        self.sign_in(self.employee)
        self.employee.set_password("An0ther-test-pass!")
        self.employee.save()
        self.drop_and_follow()
        response = self.client.post(reverse("login"), {"username": self.employee.email, "password": "An0ther-test-pass!"})
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

    def test_a_failed_sign_in_does_not_use_up_the_message(self):
        self.sign_in(self.employee)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.client.get(reverse("profile"))
        self.client.post(reverse("login"), {"username": "x@one.test", "password": "wrong"})
        self.assert_message(self.login_page(), "access")

    def test_a_background_request_does_not_use_up_the_message(self):
        self.sign_in(self.employee)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.client.get(reverse("profile"))
        for destination in ("empty", "image"):
            self.assert_no_message(self.client.get(reverse("login"), HTTP_SEC_FETCH_DEST=destination))
        self.assert_message(self.client.get(reverse("login"), HTTP_SEC_FETCH_DEST="document"), "access")

    def test_a_turned_off_super_admin_is_not_told_about_an_organization(self):
        owner = User.objects.create_superuser(email="owner@platform.test", password=PASSWORD)
        self.client.force_login(owner)
        User.objects.filter(pk=owner.pk).update(is_active=False)
        self.assert_message(self.drop_and_follow(), "signed_out")

    def test_a_late_request_with_the_old_session_does_not_lose_the_message(self):
        # UX-399: dashboard refreshes sent together all carry the old session cookie.
        for change in ("password", "off"):
            with self.subTest(change):
                user = make_person(self.org, Role.EMPLOYEE, f"{change}@one.test")
                browser = Client()
                browser.force_login(user)
                old = browser.cookies["sessionid"].value
                if change == "password":
                    user.set_password("An0ther-test-pass!")
                    user.save()
                else:
                    User.objects.filter(pk=user.pk).update(is_active=False)
                browser.get(reverse("profile"))
                late = Client()
                late.cookies["sessionid"] = old
                # The browser applies the late response's cookies on top of the first one's.
                for name, morsel in late.get(reverse("profile")).cookies.items():
                    browser.cookies[name] = morsel
                self.assert_message(self.login_page(browser), "signed_out" if change == "password" else "access")

    def test_an_edited_cookie_cannot_choose_the_message(self):
        self.client.cookies["signed_out_reason"] = "organization"
        self.assert_no_message(self.login_page())

    def test_signing_in_clears_a_reason_nobody_read(self):
        self.sign_in(self.employee)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.client.get(reverse("profile"))
        self.client.post(reverse("login"), {"username": self.admin.email, "password": PASSWORD})
        self.client.post(reverse("logout"))
        self.assert_no_message(self.login_page())

    def test_no_message_after_pressing_sign_out(self):
        self.sign_in(self.employee)
        self.client.post(reverse("logout"))
        self.assert_no_message(self.login_page())

    def test_no_message_for_a_new_visitor_or_a_link_that_asks_for_one(self):
        self.assert_no_message(self.login_page())
        self.assert_no_message(self.client.get(reverse("login") + "?reason=organization&signed_out_reason=access"))

    def test_the_reason_stays_in_the_browser_it_happened_in(self):
        self.sign_in(self.employee)
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.client.get(reverse("profile"))
        self.assert_no_message(self.login_page(Client()))


class ErrorPageTests(Base):
    def test_forbidden_page(self):
        self.client.force_login(self.employee)
        response = self.client.get(reverse("person_list"))
        self.assertContains(response, "You cannot open this page", status_code=403)
        self.assertContains(response, "Go to your dashboard", status_code=403)
        self.assertContains(response, f'href="{reverse("dashboard")}"', status_code=403)

    def test_not_found_page_does_not_echo_the_address(self):
        self.client.force_login(self.employee)
        response = self.client.get("/no-such-page-zq81/?name=secret-zq81")
        self.assertContains(response, "Page not found", status_code=404)
        self.assertContains(response, "Go to your dashboard", status_code=404)
        self.assertNotContains(response, "zq81", status_code=404)

    def test_not_found_for_a_visitor_offers_sign_in_and_no_navigation(self):
        response = self.client.get("/no-such-page/")
        self.assertContains(response, "Go to sign in", status_code=404)
        self.assertNotContains(response, "Go to your dashboard", status_code=404)
        self.assertNotContains(response, "Main navigation", status_code=404)

    def test_another_organizations_record_looks_like_a_missing_one(self):
        other = Organization.objects.create(name="Org Two Hidden")
        outsider = make_person(other, Role.EMPLOYEE, "hidden@two.test")
        self.client.force_login(self.admin)
        response = self.client.get(reverse("person_detail", args=[outsider.pk]))
        self.assertContains(response, "Page not found", status_code=404)
        self.assertNotContains(response, "hidden@two.test", status_code=404)
        self.assertNotContains(response, "Org Two Hidden", status_code=404)

    @override_settings(DEBUG=False)
    def test_rejected_form_uses_the_product_page(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse("login"), {"username": "a@one.test", "password": "x"})
        self.assertContains(response, "This form could not be sent", status_code=403)
        self.assertNotContains(response, "CSRF verification failed", status_code=403)
