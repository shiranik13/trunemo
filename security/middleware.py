import math
import unicodedata
from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.db import DatabaseError
from django.db.models import F
from django.http import HttpResponse
from django.utils import timezone
from django.utils.cache import patch_cache_control

from .audit import client_ip, digest, record
from .models import RateLimitCounter


def consume(scope, identity, limit, seconds, now):
    """An atomic, fixed-window quota shared by every worker via the database."""
    timestamp = now.timestamp()
    window = math.floor(timestamp / seconds)
    end = datetime.fromtimestamp((window + 1) * seconds, tz=dt_timezone.utc)
    key = digest(f"{scope}:{identity}:{window}")
    RateLimitCounter.objects.get_or_create(key=key, defaults={"expires_at": end})
    allowed = RateLimitCounter.objects.filter(key=key, count__lt=limit).update(count=F("count") + 1)
    return bool(allowed), max(1, math.ceil(end.timestamp() - timestamp))


class RateLimitMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Static assets are served by WhiteNoise/the web server. Health checks
        # intentionally remain available even when the database is unavailable.
        if request.path == "/healthz/" or request.path.startswith(settings.STATIC_URL):
            return self.get_response(request)
        request.get_host()  # Validate the host before accessing the database.
        try:
            limit, seconds = settings.SECURITY_RATE_LIMITS["global"]
            allowed, retry = consume("global", client_ip(request), limit, seconds, timezone.now())
        except DatabaseError:
            record("rate_limit_store_unavailable", request)
            return self.unavailable()
        if not allowed:
            return self.blocked(request, "global", retry)
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method != "POST":
            return None
        match = request.resolver_match
        name = match.url_name or ""
        scope = "signup" if name == "signup" else "login" if name == "login" else "password_reset" if "password_reset" in name else None
        if scope is None:
            return None
        limit, seconds = settings.SECURITY_RATE_LIMITS[scope]
        identities = [(f"{scope}-ip", client_ip(request))]
        if scope == "login":
            username = unicodedata.normalize("NFKC", request.POST.get("username", "").strip()).casefold()
            if username:
                identities.append(("login-account", username))
        try:
            for bucket, identity in identities:
                allowed, retry = consume(bucket, identity, limit, seconds, timezone.now())
                if not allowed:
                    return self.blocked(request, scope, retry)
        except DatabaseError:
            record("rate_limit_store_unavailable", request)
            return self.unavailable()
        return None

    @staticmethod
    def blocked(request, scope, retry):
        record("rate_limited", request, scope=scope)
        response = HttpResponse("Too many requests. Please try again later.", status=429, content_type="text/plain; charset=utf-8")
        response["Retry-After"] = str(retry)
        patch_cache_control(response, no_store=True)
        return response

    @staticmethod
    def unavailable():
        response = HttpResponse("Temporarily unavailable. Please try again later.", status=503, content_type="text/plain; charset=utf-8")
        response["Retry-After"] = "60"
        patch_cache_control(response, no_store=True)
        return response


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # Inline styles are needed by GSAP/flatpickr and Django admin widgets.
        # Inline scripts, eval, third-party scripts, frames, and plugins are denied.
        directives = [
            "default-src 'self'", "script-src 'self'", "script-src-attr 'none'",
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
            "font-src 'self' https://fonts.gstatic.com", "img-src 'self' data:",
            "connect-src 'self'", "object-src 'none'", "base-uri 'none'",
            "frame-ancestors 'none'", "form-action 'self'",
        ]
        if not settings.DEBUG:
            directives.append("upgrade-insecure-requests")
        response.setdefault("Content-Security-Policy", "; ".join(directives))
        response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", "same-origin")
        response.setdefault("X-Frame-Options", "DENY")
        user = getattr(request, "user", None)
        match = getattr(request, "resolver_match", None)
        if (user is not None and user.is_authenticated) or (match and (match.app_name == "admin" or match.url_name in {"login", "signup", "profile"})):
            patch_cache_control(response, private=True, no_store=True)
        location = response.get("Location", "")
        if response.status_code == 302 and (location.startswith("/accounts/login/") or location.startswith("/admin/login/")):
            record("authentication_required", request)
        if response.status_code == 403 or (response.status_code == 404 and user is not None and user.is_authenticated):
            record("access_denied", request, status=response.status_code)
        if match and match.app_name == "admin" and request.method not in {"GET", "HEAD", "OPTIONS"}:
            record("admin_request", request, status=response.status_code)
        return response
