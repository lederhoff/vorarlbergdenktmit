"""Settings for a password-protected test server behind a TLS reverse proxy.

Used by deploy/testserver/docker-compose.yml. Everything instance-specific is
read from environment variables so that no secrets live in the repository.
"""

import os

from .docker import *

SITE_DOMAIN = os.environ["SITE_DOMAIN"]
SECRET_KEY = os.environ["SECRET_KEY"]

ALLOWED_HOSTS = [SITE_DOMAIN]
CSRF_TRUSTED_ORIGINS = [f"https://{SITE_DOMAIN}"]
WAGTAILADMIN_BASE_URL = f"https://{SITE_DOMAIN}"

# TLS is terminated by the reverse proxy (Caddy), which sets this header.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Shows a notice on every page that this is not an official service.
TEST_SYSTEM_NOTICE = True

# Mail is printed to the container log unless an SMTP server is configured.
if os.environ.get("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ["EMAIL_HOST"]
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "1") not in ("0", "false")
    DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER)
