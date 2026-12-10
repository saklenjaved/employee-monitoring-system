"""Settings for a developer's computer. `manage.py` uses this file; the production server uses settings.py.

It starts from the production settings and changes only what development needs. Values come from
monitoring-platform/.env (copy .env.example), and a real environment variable wins over the file.
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file(path):
    """Read KEY=VALUE lines from a .env file into the environment. A variable that is already set wins."""
    # The tests never read a developer's .env file, so local settings cannot change their results.
    if sys.argv[1:2] == ["test"] or os.environ.get("DJANGO_SKIP_ENV_FILE") == "1" or not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.strip().partition("=")
        if separator and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file(BASE_DIR / ".env")

from .settings import *  # noqa: E402,F401,F403  (the production settings, changed below)

# True only for "manage.py test": the tests run on fakes.
RUNNING_TESTS = sys.argv[1:2] == ["test"]

# Set DJANGO_DEBUG=0 while the server is public (a tunnel), so an error page shows no internal details.
DEBUG = os.environ.get("DJANGO_DEBUG", "1") != "0"
DEV_MODE = True
# runserver builds the dashboard totals by itself (analytics/management/commands/runserver.py). The app that
# replaces a command must be listed before django.contrib.staticfiles, which also provides runserver.
INSTALLED_APPS = ["analytics", *(app for app in INSTALLED_APPS if app != "analytics")]  # noqa: F405
AUTO_SUMMARY_SECONDS = 15
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-not-for-production")

ALLOWED_HOSTS = ["*"]
# Lets forms post from an ngrok tunnel (a phone testing an activation link) without editing this file.
CSRF_TRUSTED_ORIGINS = ["https://*.ngrok-free.app", "https://*.ngrok-free.dev", "https://*.ngrok.app"]

# SQLite is the default. SQLITE_PATH lets demo data live in its own file (for example demo.sqlite3).
# DB_ENGINE=postgres uses the container from docker-compose.yml.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / os.environ.get("SQLITE_PATH", "db.sqlite3"),
        # A page of screenshot thumbnails writes one audit row per image at once. Take the write lock up
        # front and wait for it, instead of failing with "database is locked".
        "OPTIONS": {"timeout": 30, "transaction_mode": "IMMEDIATE"},
    }
}
if os.environ.get("DB_ENGINE") == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", "employee_monitoring"),
            "USER": os.environ.get("DB_USER", "monitoring"),
            "PASSWORD": os.environ.get("DB_PASSWORD", "dev_password"),
            "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
            "PORT": os.environ.get("DB_PORT", "5433"),  # matches docker-compose.yml
        }
    }

# Email: Brevo's HTTPS API when BREVO_API_KEY is set, otherwise SMTP (for example Gmail). See .env.example.
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
if BREVO_API_KEY:
    EMAIL_BACKEND = "config.brevo_email.BrevoEmailBackend"
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "1") == "1"

# The website's own address, used in email links. Set SITE_URL in .env to a tunnel address to open links from a phone.
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:8000").rstrip("/")
# The local HTTPS server for agent tests (scripts/run_https.ps1), and the development CA the agent trusts.
AGENT_BASE_URL = os.environ.get("AGENT_BASE_URL", "https://127.0.0.1:8443/api/agent/v1")
AGENT_CA_BUNDLE = os.environ.get("AGENT_CA_BUNDLE", "monitoring-platform/certs/rootCA.pem")

# Screenshots stay on this computer's disk. SCREENSHOT_STORAGE=screenshots.storage.S3Storage switches to the
# local S3 stand-in (scripts/dev_s3.py), which the values below point at.
SCREENSHOT_STORAGE = os.environ.get("SCREENSHOT_STORAGE", "screenshots.storage.LocalStorage")
SCREENSHOT_LOCAL_DIR = os.environ.get("SCREENSHOT_LOCAL_DIR", str(BASE_DIR / "screenshot_data"))
S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL", "https://127.0.0.1:9100")
S3_CA_BUNDLE = os.environ.get("S3_CA_BUNDLE", str(BASE_DIR / "certs" / "cert.pem"))
S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID", "dev")
S3_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_ACCESS_KEY", "dev-secret")

# No HTTPS redirect or secure cookies on http://127.0.0.1.
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_HSTS_SECONDS = 0
SECURE_PROXY_SSL_HEADER = None



def _setup_window_minutes(text, default):
    """The setup window length from .env, for a demo where install and approval need more time."""
    if not text:
        return default
    if not text.isdigit() or not 1 <= int(text) <= 60:
        raise ValueError("SETUP_WINDOW_MINUTES must be a whole number from 1 to 60.")
    return int(text)


SETUP_WINDOW_MINUTES = _setup_window_minutes(os.environ.get("SETUP_WINDOW_MINUTES"), SETUP_WINDOW_MINUTES)  # noqa: F405

if RUNNING_TESTS:
    # A fast password hasher and an in-memory screenshot store keep the test suite quick and offline.
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    SCREENSHOT_STORAGE = "screenshots.tests.fakes.FakeStorage"
