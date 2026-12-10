"""Django settings for the Employee Monitoring platform: the production defaults.

This file holds plain values only: no conditions, loops or helper functions. Anything that is only
for a developer's computer lives in settings_local.py, which builds on this file.
Secrets come from environment variables, never from source code.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = False
# True only in settings_local.py. Code that must behave differently in development reads this.
DEV_MODE = False

# An empty key makes Django refuse to start, so a server without DJANGO_SECRET_KEY never runs.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")

# Filled in when the production address is known.
ALLOWED_HOSTS = []
CSRF_TRUSTED_ORIGINS = []

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    # Project apps (TAD section 3).
    "organizations",
    "accounts",
    "audit",
    "workforce",
    "devices",
    "monitoring",
    "productivity",
    "analytics",
    "screenshots",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves the collected static files. Must sit right after SecurityMiddleware.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.middleware.MembershipMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database: PostgreSQL over TLS. The connection details come from the environment.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", ""),
        "USER": os.environ.get("DB_USER", ""),
        "PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "HOST": os.environ.get("DB_HOST", ""),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "OPTIONS": {"sslmode": "require"},
        # Reuse each database connection for up to a minute instead of opening a new one per request.
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}

AUTH_USER_MODEL = "accounts.User"
# The same email can have a separate account in each organization, so sign-in uses our own backend.
AUTHENTICATION_BACKENDS = ["accounts.backends.OrganizationBackend"]
# Django warns that "email" is not unique. It is unique per organization (and for the Super Admin), as the backend expects.
SILENCED_SYSTEM_CHECKS = ["auth.W004"]
LOGIN_URL = "login"
# After sign-in, "dashboard" sends each role to its own dashboard.
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"
# One-time links (invitations and password resets) expire after 72 hours.
PASSWORD_RESET_TIMEOUT = 60 * 60 * 72

# Email (password reset, invitations and activation codes) over SMTP. The server and its login come from the
# environment. With no EMAIL_HOST, sending fails and the app says the email could not be sent
# (see accounts/checks.py for the startup error).
BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "")
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = 587
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
# Stop waiting on a mail server after this many seconds, so a blocked SMTP port cannot hang a web request.
EMAIL_TIMEOUT = 10
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "no-reply@example.invalid")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
# Time zone for showing times to people (Indian Standard Time). Stored times stay in UTC; the org policy zone is separate.
DISPLAY_TIMEZONE = "Asia/Kolkata"
# Django's default zone for showing times in templates: the same IST. Database values stay in UTC (USE_TZ = True).
TIME_ZONE = DISPLAY_TIMEZONE
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]  # app.js and other shared files

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024  # same size limit as an event batch

# Account messages (sign-in, password reset) go to the server log, so a skipped or sent email is visible.
# They never include an email address.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {
        "accounts": {"handlers": ["console"], "level": "INFO", "propagate": False},
        # Only real server errors (5xx); a 403 or 404 is normal and would only fill the log.
        "django.request": {"level": "ERROR"},
    },
    # Everything else goes to the console at WARNING and above, so the server log shows the traceback of a 500 error.
    "root": {"handlers": ["console"], "level": "WARNING"},
}

# Agent API (contracts/api-contract.yaml). Each API view lists its own authentication.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "EXCEPTION_HANDLER": "devices.api_errors.agent_exception_handler",
    # Per device, except registration and pairing requests (per IP address). Defaults to confirm. An agent catching up on
    # a full queue of 10,000 events sends 20 batches, well inside the events limit.
    "DEFAULT_THROTTLE_RATES": {
        "agent_register": "10/hour",
        # A PC asking to be connected. It needs a valid install token, and the employee still approves it with a
        # password. A waiting PC asks about 6 times an hour, and several PCs can share one address.
        "agent_pairing_request": "60/hour",
        "agent_events": "60/minute",
        "agent_calls": "30/minute",
        "agent_pairing_poll": "600/hour",
    },
}

# Screenshot storage: a private S3 bucket (TAD section 7). S3_ENDPOINT_URL stays empty for real Amazon S3, and
# the access keys stay empty so the server's own role is used.
SCREENSHOT_STORAGE = "screenshots.storage.S3Storage"
SCREENSHOT_LOCAL_DIR = str(BASE_DIR / "screenshot_data")  # used only by the development storage
S3_BUCKET = os.environ.get("S3_BUCKET", "employee-monitoring-screenshots")
S3_REGION = os.environ.get("S3_REGION", "us-east-1")
S3_ENDPOINT_URL = ""
S3_CA_BUNDLE = ""
S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = os.environ.get("S3_SECRET_ACCESS_KEY", "")
# How long the signed links last (seconds). Defaults to confirm.
SCREENSHOT_UPLOAD_LINK_SECONDS = 300
SCREENSHOT_VIEW_LINK_SECONDS = 60
# An upload that was authorized but never finished is given up after this long.
SCREENSHOT_UPLOAD_GIVE_UP_SECONDS = 3600

# How long a device credential and a registration code stay valid (days).
# Both values are defaults to confirm.
AGENT_CREDENTIAL_DAYS = 30
REGISTRATION_CODE_DAYS = 7
# A device counts as online if the agent's last accepted request is newer than this (seconds).
# The agent sends one every 30 s, so a shut-down PC shows as offline in 1 to 2 minutes and one lost heartbeat
# does not.
DEVICE_ONLINE_SECONDS = 90
# The agent's settings, shown to the Admin on the registration code page: the API address the agent uses and the
# certificate file it trusts. Filled in when the production address is known.
AGENT_BASE_URL = ""
AGENT_CA_BUNDLE = ""

# The website's own address, used in email links and to send an employee's browser to their dashboard.
# Filled in when the production address is known.
SITE_URL = ""

# HTTPS everywhere (TAD section 11).
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
# The server sits behind a proxy that ends HTTPS and passes the original scheme in this header.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Starting monitoring from the dashboard (PIN). A start waits this long for the agent to confirm (seconds).
MONITORING_START_TIMEOUT_SECONDS = 10 * 60
# How long an old approval request waits for the employee. "Start monitoring" no longer creates these.
MONITORING_APPROVAL_TIMEOUT_SECONDS = 24 * 60 * 60
# How long a confirmed monitoring start collects is set by the Admin in Screenshot settings (monitoring_minutes).

# Employee pairing (docs/architecture-and-features.md, section 5.3). Both values are defaults to confirm.
SETUP_WINDOW_MINUTES = 2  # how long a setup window lets the employee approve a PC; it blocks other employees meanwhile
PAIRING_REQUEST_MINUTES = 10  # how long a PC's pairing request waits for approval

# The built installer (agent/build.ps1 copies it here). Served only to logged-in users, never as a public static file. Unsigned unless agent/build.ps1 signed it.
AGENT_INSTALLER_PATH = str(BASE_DIR / "agent_dist" / "WinAgentSetup.exe")
