"""DEMO-1 and DEMO-8: the local settings a public demo needs. Each test tries to leave the server weak or broken."""
from django.test import SimpleTestCase

from config.settings_local import _setup_window_minutes

from .test_settings_files import load


class DebugSwitchTests(SimpleTestCase):
    def test_debug_is_off_only_for_the_value_0(self):
        self.assertFalse(load("settings_local", DJANGO_DEBUG="0").DEBUG)
        self.assertTrue(load("settings_local", DJANGO_DEBUG="1").DEBUG)
        self.assertTrue(load("settings_local").DEBUG)

    def test_debug_off_keeps_the_rest_of_development(self):
        module = load("settings_local", DJANGO_DEBUG="0")
        self.assertTrue(module.DEV_MODE)  # local screenshot storage needs it
        self.assertFalse(module.SECURE_SSL_REDIRECT)

    def test_the_secret_key_from_the_environment_replaces_the_public_one(self):
        self.assertEqual(load("settings_local", DJANGO_SECRET_KEY="s" * 50).SECRET_KEY, "s" * 50)


class SetupWindowTests(SimpleTestCase):
    def test_the_product_default_stays_without_a_value(self):
        self.assertEqual(load("settings_local", SETUP_WINDOW_MINUTES="").SETUP_WINDOW_MINUTES, 2)

    def test_a_demo_value_is_used(self):
        self.assertEqual(load("settings_local", SETUP_WINDOW_MINUTES="10").SETUP_WINDOW_MINUTES, 10)

    def test_production_ignores_the_variable(self):
        self.assertEqual(load("settings", SETUP_WINDOW_MINUTES="60").SETUP_WINDOW_MINUTES, 2)

    def test_both_limits_are_accepted(self):
        self.assertEqual((_setup_window_minutes("1", 2), _setup_window_minutes("60", 2)), (1, 60))

    def test_a_value_that_would_close_or_never_close_the_window_stops_the_server(self):
        for text in ("0", "61", "-5", "ten", "2.5", " "):
            with self.subTest(text=text), self.assertRaises(ValueError):
                _setup_window_minutes(text, 2)
