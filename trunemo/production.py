from .settings import *  # noqa: F403

import dj_database_url


DEBUG = False
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
ALLOWED_HOSTS = [os.environ["RENDER_EXTERNAL_HOSTNAME"]]

DATABASES = {"default": dj_database_url.parse(os.environ["DATABASE_URL"], conn_max_age=60)}

MIDDLEWARE = [
    *MIDDLEWARE[:2],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[2:],
]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
# Render public traffic is behind Cloudflare, which overwrites this header.
# Do not enable this trust when serving Django directly on another host.
SECURITY_CLIENT_IP_HEADER = "HTTP_CF_CONNECTING_IP"

# Keep existing verify-ca/verify-full settings; require encrypted PostgreSQL otherwise.
DATABASES["default"].setdefault("OPTIONS", {})
if DATABASES["default"]["OPTIONS"].get("sslmode") not in {"require", "verify-ca", "verify-full"}:
    DATABASES["default"]["OPTIONS"]["sslmode"] = "require"
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
