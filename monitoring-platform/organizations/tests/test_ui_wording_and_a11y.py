"""Sign-in wording, theme icon on signed-out pages, dialog titles and alert errors (tickets UX-6, 7, 18, 19, 23, 37)."""
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from organizations.models import Organization

PASSWORD = "a-long-test-password-1"


class SignedOutPageTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_theme_icon_symbols_are_on_every_signed_out_page(self):
        for name in ("login", "password_reset", "password_reset_done"):
            html = self.client.get(reverse(name)).content.decode()
            self.assertIn('id="i-moon"', html, name)
            self.assertIn('id="i-sun"', html, name)

    def test_no_signed_out_page_says_log_in(self):
        for name in ("login", "password_reset", "password_reset_done", "password_reset_complete"):
            html = self.client.get(reverse(name)).content.decode().lower()
            self.assertNotIn("log in", html, name)
            self.assertNotIn("log out", html, name)

    def test_a_failed_sign_in_error_is_announced(self):
        response = self.client.post(reverse("login"), {"username": "nobody@x.test", "password": "wrong-password-1"})
        self.assertContains(response, 'class="field-error" role="alert"')


class SignedInPageTests(TestCase):
    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.org = Organization.objects.create(name="Northwind Analytics")
        cls.super_admin = User.objects.create_superuser(email="super@platform.test", password=PASSWORD, full_name="Super")

    def test_password_change_has_show_hide_buttons(self):
        self.client.force_login(self.super_admin)
        self.assertContains(self.client.get(reverse("password_change")), "data-password-toggle")

    def test_profile_has_one_name_everywhere(self):
        self.client.force_login(self.super_admin)
        html = self.client.get(reverse("profile")).content.decode()
        self.assertNotIn("Your profile", html)
        self.assertIn("My profile", html)

    def test_every_confirmation_has_a_title_that_names_the_action(self):
        self.client.force_login(self.super_admin)
        html = self.client.get(reverse("organization_list")).content.decode()
        self.assertIn('data-confirm-title="Deactivate this organization?"', html)


class BusyAndErrorWiringTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_sign_in_says_what_is_wrong_in_plain_words(self):
        response = self.client.post(reverse("login"), {"username": "nobody@x.test", "password": "wrong-password-1"})
        self.assertContains(response, "The email or password is not right. Check both and try again.")
        self.assertNotContains(response, "case-sensitive")

    def test_sign_in_uses_the_shared_busy_state_not_a_page_script(self):
        html = self.client.get(reverse("login")).content.decode()
        self.assertIn('data-busy-text="Signing in', html)
        main = html[html.index("<main"):html.index("</main>")]
        self.assertNotIn("<script", main)

    def test_field_errors_carry_the_hook_that_marks_the_field(self):
        response = self.client.post(reverse("password_reset"), {"email": "not-an-email"})
        self.assertContains(response, "data-error-for=")

    def test_the_sidebar_footer_is_not_a_second_link_to_the_profile(self):
        admin = User.objects.create_superuser(email="s9@platform.test", password=PASSWORD, full_name="S")
        self.client.force_login(admin)
        html = self.client.get(reverse("organization_list")).content.decode()
        footer = html[html.index('class="sidebar-user"'):]
        footer = footer[: footer.index("</div>")]
        self.assertNotIn("<a ", footer)
        self.assertEqual(html.count('href="/account/"'), 1)
