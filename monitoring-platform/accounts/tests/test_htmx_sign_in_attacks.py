"""UX-111 attacks: a background refresh (HTMX) must never receive the sign-in page as its body.

Intended behaviour (ticket UX-111 and the brief):
- An HTMX request with no valid session, a deactivated organization, or no active membership gets an
  empty response with an HX-Redirect header pointing at the sign-in page. Never a 302 with a body.
- A normal full-page request in the same situations still gets a 302 to sign-in.
- A wrong-role HTMX request stays 403. It is not a sign-in redirect and does not sign the user out.
- Nothing about another organization appears in these responses.
"""
from urllib.parse import parse_qs, urlsplit

from django.test import TestCase
from django.urls import reverse

from django.utils import timezone

from accounts.models import EndReason, Membership, MembershipStatus, Role
from accounts.tests.factories import PASSWORD, make_org, make_super_admin, make_user

HX = {"HTTP_HX_REQUEST": "true"}
CANARY_QUERY = "zqcanary9"


class UX111SetUp(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a = make_org("Org A")
        cls.org_b = make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.manager_a = make_user("manager@a.test", Role.MANAGER, cls.org_a)
        cls.employee_a = make_user("employee@a.test", Role.EMPLOYEE, cls.org_a)
        cls.employee_b = make_user("bea@b.test", Role.EMPLOYEE, cls.org_b, "Bea Secret")
        cls.super_admin = make_super_admin()

    def login_url(self):
        return reverse("login")

    def assert_in_place_sign_in(self, response):
        """The HTMX sign-in answer: nothing to swap, and the browser is told where to go."""
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"")
        self.assertTrue(response["HX-Redirect"].startswith(self.login_url()))
        self.assertNotIn("Location", response)

    def assert_signed_out(self):
        self.assertNotIn("_auth_user_id", self.client.session)


class SignedOutHtmxTests(UX111SetUp):
    def panel_urls(self):
        return [
            reverse("dashboard_live"),
            reverse("dashboard_me"),
            reverse("dashboard_organization"),
            reverse("dashboard_employee_live", args=[self.employee_a.pk]),
            reverse("person_setup_status", args=[1]),
            reverse("organization_figures", args=[self.org_a.pk]),
        ]

    def test_signed_out_refresh_of_every_polling_panel_gets_in_place_sign_in(self):
        for url in self.panel_urls():
            with self.subTest(url=url):
                self.assert_in_place_sign_in(self.client.get(url, **HX))

    def test_signed_out_post_from_htmx_gets_in_place_sign_in(self):
        response = self.client.post(reverse("unclassified_classify"), {"x": "1"}, **HX)
        self.assert_in_place_sign_in(response)

    def test_signed_out_full_page_visit_to_panel_url_is_still_a_302(self):
        for url in self.panel_urls():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(response.url.startswith(self.login_url()))
                self.assertNotIn("HX-Redirect", response)

    def test_htmx_sign_in_answer_never_carries_a_302_status(self):
        response = self.client.get(reverse("dashboard_live"), **HX)
        self.assertNotEqual(response.status_code, 302)
        self.assertNotIn("Location", response)

    def test_htmx_sign_in_redirect_does_not_carry_the_panel_query_text(self):
        # Attack: a search term in the polled URL (for example a person's name) must not be copied
        # into the sign-in URL, which the browser keeps in history. The brief names the query as a
        # leak to check. Rule ui-ux-standard §5: no personal data in URLs.
        url = reverse("dashboard_organization") + "?q=" + CANARY_QUERY
        response = self.client.get(url, **HX)
        self.assertNotIn(CANARY_QUERY, response["HX-Redirect"])

    def test_htmx_sign_in_redirect_does_not_carry_organization_names(self):
        response = self.client.get(reverse("dashboard_live"), **HX)
        self.assertNotIn("Org A", response["HX-Redirect"])
        self.assertNotIn("Org B", response["HX-Redirect"])

    def test_anonymous_htmx_request_to_the_sign_in_page_does_not_loop(self):
        # The sign-in page itself is not role-protected. An anonymous HTMX request must get the page,
        # not another HX-Redirect to itself.
        response = self.client.get(self.login_url(), **HX)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("HX-Redirect", response)


class ReturnPageHtmxTests(UX111SetUp):
    """After signing in again the user must land on the page they were on, never on a panel fragment."""

    def redirect_for(self, current_url=None):
        headers = dict(HX)
        if current_url is not None:
            headers["HTTP_HX_CURRENT_URL"] = current_url
        return self.client.get(reverse("dashboard_live"), **headers)["HX-Redirect"]

    def next_value(self, location):
        return parse_qs(urlsplit(location).query).get("next", [None])[0]

    def test_next_is_the_page_not_the_refreshed_panel(self):
        page = reverse("dashboard_organization")
        location = self.redirect_for("http://testserver" + page)
        self.assertEqual(self.next_value(location), page)

    def test_signing_in_from_that_link_lands_on_the_page(self):
        page = reverse("dashboard_organization")
        location = self.redirect_for("http://testserver" + page)
        response = self.client.post(location, {"username": "admin@a.test", "password": PASSWORD})
        self.assertRedirects(response, page)

    def test_search_text_on_the_page_address_is_dropped(self):
        location = self.redirect_for("http://testserver/workforce/people/?q=" + CANARY_QUERY + "#" + CANARY_QUERY)
        self.assertNotIn(CANARY_QUERY, location)
        self.assertEqual(self.next_value(location), "/workforce/people/")

    def test_no_current_page_means_no_next_rather_than_the_panel(self):
        for current in (None, "", "not a url", "http://[broken"):
            with self.subTest(current=current):
                self.assertEqual(self.redirect_for(current), self.login_url())

    def test_a_forged_page_address_cannot_send_the_user_to_another_site(self):
        for current in ("https://evil.example/steal", "http://testserver//evil.example/steal", "//evil.example//x"):
            with self.subTest(current=current):
                target = self.next_value(self.redirect_for(current))
                self.assertTrue(target.startswith("/"))
                self.assertFalse(target.startswith("//"))


    def test_a_very_long_page_address_still_gets_plain_sign_in(self):
        self.assertEqual(self.redirect_for("http://testserver/" + "a" * 70000), self.login_url())

    def test_a_backslash_address_never_lands_on_another_host_after_sign_in(self):
        location = self.redirect_for("http://testserver/\\evil.example")
        response = self.client.post(location, {"username": "admin@a.test", "password": PASSWORD})
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("evil.example", response["Location"])


class DeactivatedOrganizationHtmxTests(UX111SetUp):
    def test_admin_of_deactivated_org_refresh_is_signed_out_in_place(self):
        self.client.force_login(self.admin_a)
        self.org_a.is_active = False
        self.org_a.save()
        self.assert_in_place_sign_in(self.client.get(reverse("dashboard_live"), **HX))
        self.assert_signed_out()

    def test_manager_of_deactivated_org_refresh_is_signed_out_in_place(self):
        self.client.force_login(self.manager_a)
        self.org_a.is_active = False
        self.org_a.save()
        self.assert_in_place_sign_in(self.client.get(reverse("dashboard_me"), **HX))
        self.assert_signed_out()

    def test_second_refresh_after_sign_out_is_also_in_place(self):
        # After the first sign-out the session is gone. The next poll must also be in place,
        # not a plain redirect that would load the sign-in page into the panel.
        self.client.force_login(self.admin_a)
        self.org_a.is_active = False
        self.org_a.save()
        self.client.get(reverse("dashboard_live"), **HX)
        self.assert_in_place_sign_in(self.client.get(reverse("dashboard_live"), **HX))

    def test_deactivated_org_full_page_visit_is_still_a_302(self):
        self.client.force_login(self.admin_a)
        self.org_a.is_active = False
        self.org_a.save()
        response = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("HX-Redirect", response)
        self.assert_signed_out()

    def test_other_organization_stays_signed_in_when_this_one_is_deactivated(self):
        self.client.force_login(self.admin_a)
        self.org_b.is_active = False
        self.org_b.save()
        response = self.client.get(reverse("dashboard_live"), **HX)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("HX-Redirect", response)
        self.assertIn("_auth_user_id", self.client.session)


class MembershipHtmxTests(UX111SetUp):
    def test_admin_with_removed_membership_refresh_is_signed_out_in_place(self):
        self.client.force_login(self.admin_a)
        Membership.objects.filter(user=self.admin_a).update(
            status=MembershipStatus.ENDED, end_reason=EndReason.REMOVED, ended_at=timezone.now()
        )
        self.assert_in_place_sign_in(self.client.get(reverse("dashboard_live"), **HX))
        self.assert_signed_out()

    def test_admin_with_pending_membership_refresh_is_signed_out_in_place(self):
        self.client.force_login(self.admin_a)
        Membership.objects.filter(user=self.admin_a).update(status=MembershipStatus.PENDING)
        self.assert_in_place_sign_in(self.client.get(reverse("dashboard_live"), **HX))
        self.assert_signed_out()

    def test_membership_removed_full_page_visit_is_still_a_302(self):
        self.client.force_login(self.admin_a)
        Membership.objects.filter(user=self.admin_a).delete()
        response = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("HX-Redirect", response)

    def test_super_admin_without_membership_refresh_is_not_signed_out(self):
        # The Super Admin has no membership by design. The middleware must not sign them out.
        self.client.force_login(self.super_admin)
        response = self.client.get(reverse("organization_figures", args=[self.org_a.pk]), **HX)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("HX-Redirect", response)
        self.assertIn("_auth_user_id", self.client.session)


class WrongRoleHtmxTests(UX111SetUp):
    def test_manager_refresh_of_admin_only_panel_is_403_not_sign_in(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_live"), **HX)
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("HX-Redirect", response)
        self.assertNotIn("Location", response)
        self.assertIn("_auth_user_id", self.client.session)

    def test_employee_refresh_of_admin_only_panel_is_403_not_sign_in(self):
        self.client.force_login(self.employee_a)
        response = self.client.get(reverse("person_setup_status", args=[1]), **HX)
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("HX-Redirect", response)
        self.assertIn("_auth_user_id", self.client.session)

    def test_admin_refresh_of_super_admin_panel_is_403_not_sign_in(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("organization_figures", args=[self.org_a.pk]), **HX)
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("HX-Redirect", response)
        self.assertIn("_auth_user_id", self.client.session)

    def test_wrong_role_refresh_does_not_leak_other_organization_data(self):
        # Admin of org A asks for an employee of org B. Not found, and no name in the body.
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard_employee_live", args=[self.employee_b.pk]), **HX)
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("Bea Secret", response.content.decode())
        self.assertNotIn("HX-Redirect", response)
        self.assertIn("_auth_user_id", self.client.session)
