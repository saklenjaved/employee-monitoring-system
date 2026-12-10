"""settings.py is the clean production file. settings_local.py is the only place for development shortcuts."""
import ast
import importlib.util
import os
import sys
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

CONFIG = Path(__file__).resolve().parents[2] / "config"
LOGIC = (ast.If, ast.IfExp, ast.For, ast.While, ast.FunctionDef, ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp, ast.Try)


def load(name, argv=("manage.py", "runserver"), **env):
    """Run a settings file from scratch with a controlled environment and return it as a module."""
    full_env = {k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_", "DB_", "EMAIL", "BREVO", "SITE_", "S3_"))}
    full_env.update(env, DJANGO_SKIP_ENV_FILE="1")  # a developer's .env must not change these checks
    spec = importlib.util.spec_from_file_location(f"config.{name}_under_test", CONFIG / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(os.environ, full_env, clear=True), mock.patch.object(sys, "argv", list(argv)):
        spec.loader.exec_module(module)
    return module


class ProductionFileStaysPlainTests(SimpleTestCase):
    def test_settings_py_has_no_conditions_loops_functions_or_comprehensions(self):
        tree = ast.parse((CONFIG / "settings.py").read_text(encoding="utf-8"))
        found = [f"line {node.lineno}: {type(node).__name__}" for node in ast.walk(tree) if isinstance(node, LOGIC)]
        self.assertEqual(found, [], "settings.py must hold plain values only; put logic in settings_local.py")

    def test_the_production_values_are_closed_by_default(self):
        module = load("settings", argv=("hypercorn", "config.asgi:application"))
        self.assertFalse(module.DEBUG)
        self.assertFalse(module.DEV_MODE)
        self.assertEqual(module.ALLOWED_HOSTS, [])
        self.assertEqual(module.CSRF_TRUSTED_ORIGINS, [])
        self.assertEqual((module.SITE_URL, module.AGENT_BASE_URL, module.S3_ENDPOINT_URL), ("", "", ""))
        self.assertEqual(module.SECRET_KEY, "")  # Django refuses to run with an empty key
        self.assertEqual(module.SCREENSHOT_STORAGE, "screenshots.storage.S3Storage")

    def test_production_forces_https_and_secure_cookies(self):
        module = load("settings")
        self.assertTrue(module.SECURE_SSL_REDIRECT)
        self.assertTrue(module.SESSION_COOKIE_SECURE)
        self.assertTrue(module.CSRF_COOKIE_SECURE)
        self.assertGreater(module.SECURE_HSTS_SECONDS, 0)
        self.assertEqual(module.SECURE_PROXY_SSL_HEADER, ("HTTP_X_FORWARDED_PROTO", "https"))

    def test_production_never_picks_up_a_development_shortcut_from_the_command_line_or_environment(self):
        module = load("settings", argv=("manage.py", "test"), DJANGO_DEBUG="1")
        self.assertFalse(module.DEBUG)
        self.assertFalse(hasattr(module, "PASSWORD_HASHERS"))
        self.assertEqual(module.SCREENSHOT_STORAGE, "screenshots.storage.S3Storage")

    def test_the_secret_key_and_database_come_from_the_environment(self):
        module = load("settings", DJANGO_SECRET_KEY="k" * 50, DB_NAME="app", DB_HOST="db.example.test", DB_PASSWORD="pw")
        database = module.DATABASES["default"]
        self.assertEqual(module.SECRET_KEY, "k" * 50)
        self.assertEqual(database["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual((database["NAME"], database["HOST"], database["PASSWORD"]), ("app", "db.example.test", "pw"))
        self.assertEqual(database["OPTIONS"], {"sslmode": "require"})
        self.assertEqual(database["CONN_MAX_AGE"], 60)

    def test_production_mail_uses_smtp_with_tls_and_a_timeout(self):
        module = load("settings", EMAIL_HOST="smtp.example.test", BREVO_API_KEY="key")
        self.assertEqual(module.EMAIL_BACKEND, "django.core.mail.backends.smtp.EmailBackend")
        self.assertEqual(module.EMAIL_HOST, "smtp.example.test")
        self.assertTrue(module.EMAIL_USE_TLS)
        self.assertEqual(module.EMAIL_TIMEOUT, 10)


class LocalFileTests(SimpleTestCase):
    def test_manage_py_uses_the_local_settings_and_the_servers_use_production(self):
        root = CONFIG.parent
        self.assertIn('"config.settings_local"', (root / "manage.py").read_text(encoding="utf-8"))
        for name in ("wsgi.py", "asgi.py"):
            text = (CONFIG / name).read_text(encoding="utf-8")
            self.assertIn('"config.settings"', text)
            self.assertNotIn("settings_local", text)

    def test_local_is_open_for_development(self):
        module = load("settings_local")
        self.assertTrue(module.DEBUG)
        self.assertTrue(module.DEV_MODE)
        self.assertEqual(module.ALLOWED_HOSTS, ["*"])
        self.assertIn("https://*.ngrok-free.app", module.CSRF_TRUSTED_ORIGINS)
        self.assertFalse(module.SECURE_SSL_REDIRECT)
        self.assertFalse(module.SESSION_COOKIE_SECURE)
        self.assertFalse(module.CSRF_COOKIE_SECURE)
        self.assertEqual(module.SCREENSHOT_STORAGE, "screenshots.storage.LocalStorage")
        self.assertEqual(module.SITE_URL, "http://127.0.0.1:8000")
        self.assertTrue(module.DATABASES["default"]["ENGINE"].endswith("sqlite3"))

    def test_local_keeps_the_production_values_it_does_not_change(self):
        production, local = load("settings"), load("settings_local")
        for name in ("MIDDLEWARE", "AUTH_USER_MODEL", "DEVICE_ONLINE_SECONDS", "REST_FRAMEWORK"):
            self.assertEqual(getattr(local, name), getattr(production, name), name)
        # The same apps. Only "analytics" moves first, so that its runserver (which builds the totals) is used.
        self.assertEqual(local.INSTALLED_APPS, ["analytics", *(a for a in production.INSTALLED_APPS if a != "analytics")])

    def test_the_site_address_comes_from_the_environment_without_a_trailing_slash(self):
        self.assertEqual(load("settings_local", SITE_URL="https://abc.ngrok-free.app/").SITE_URL, "https://abc.ngrok-free.app")

    def test_a_brevo_key_switches_local_mail_to_the_https_api(self):
        self.assertEqual(load("settings_local", BREVO_API_KEY="key").EMAIL_BACKEND, "config.brevo_email.BrevoEmailBackend")
        self.assertEqual(load("settings_local").EMAIL_BACKEND, "django.core.mail.backends.smtp.EmailBackend")

    def test_tls_can_be_switched_off_for_a_local_mail_server(self):
        module = load("settings_local", EMAIL_HOST="localhost", EMAIL_USE_TLS="0", EMAIL_PORT="1025")
        self.assertFalse(module.EMAIL_USE_TLS)
        self.assertEqual(module.EMAIL_PORT, 1025)

    def test_postgres_is_used_only_when_asked_for(self):
        module = load("settings_local", DB_ENGINE="postgres", DB_PASSWORD="pw")
        self.assertTrue(module.DATABASES["default"]["ENGINE"].endswith("postgresql"))
        self.assertEqual(module.DATABASES["default"]["PASSWORD"], "pw")

    def test_the_test_run_gets_the_fast_hasher_and_fake_storage_and_other_commands_do_not(self):
        testing = load("settings_local", argv=("manage.py", "test"))
        self.assertIn("MD5PasswordHasher", testing.PASSWORD_HASHERS[0])
        self.assertEqual(testing.SCREENSHOT_STORAGE, "screenshots.tests.fakes.FakeStorage")
        normal = load("settings_local", argv=("manage.py", "migrate"))
        self.assertFalse(hasattr(normal, "PASSWORD_HASHERS"))
        self.assertEqual(normal.SCREENSHOT_STORAGE, "screenshots.storage.LocalStorage")

    def test_a_process_with_the_word_test_in_its_arguments_does_not_get_the_fake_storage(self):
        module = load("settings_local", argv=("gunicorn", "--name", "test"))
        self.assertEqual(module.SCREENSHOT_STORAGE, "screenshots.storage.LocalStorage")
