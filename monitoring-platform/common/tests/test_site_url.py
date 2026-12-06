"""Email links use SITE_URL when it is set, so they open from other devices (ENV-6)."""
from django.test import RequestFactory, SimpleTestCase, override_settings

from common.site_url import public_url


class PublicUrlTests(SimpleTestCase):
    def setUp(self):
        # The request as the Super Admin's browser sends it: the local address.
        self.request = RequestFactory().get("/platform/organizations/6/", HTTP_HOST="127.0.0.1:8000")

    @override_settings(SITE_URL="https://abc.ngrok-free.app")
    def test_site_url_is_used_even_when_the_request_is_local(self):
        self.assertEqual(public_url(self.request, "/activate/"), "https://abc.ngrok-free.app/activate/")

    @override_settings(SITE_URL="https://abc.ngrok-free.app/")
    def test_a_trailing_slash_on_site_url_does_not_double_up(self):
        self.assertEqual(public_url(self.request, "/activate/"), "https://abc.ngrok-free.app/activate/")

    @override_settings(SITE_URL="")
    def test_without_site_url_the_request_address_is_used(self):
        self.assertEqual(public_url(self.request, "/activate/"), "http://127.0.0.1:8000/activate/")
