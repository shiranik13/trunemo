from datetime import timedelta
from io import BytesIO, StringIO
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import identify_hasher, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import OperationalError
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice
from openpyxl import load_workbook

from events.models import Event, Gift, Guest, GuestGroup, Payment
from .audit import client_ip
from .middleware import consume
from .models import RateLimitCounter


class SecurityTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="security-owner", password="Unrelated-long-passphrase-2026!")

    def test_password_policy_and_hashes(self):
        self.assertEqual(identify_hasher(self.user.password).algorithm, "argon2")
        self.assertNotIn("Unrelated-long-passphrase-2026!", self.user.password)
        self.assertTrue(self.user.check_password("Unrelated-long-passphrase-2026!"))
        self.assertNotEqual(make_password("A long sample password"), make_password("A long sample password"))
        for weak in ("short", "123456789012", "security-owner"):
            with self.subTest(weak=weak), self.assertRaises(ValidationError):
                validate_password(weak, user=self.user)
        validate_password("A distinct long passphrase 2026!")

    def test_legacy_password_still_logs_in_and_upgrades(self):
        self.user.password = make_password("Legacy-password-123!", hasher="pbkdf2_sha256")
        self.user.save(update_fields=["password"])
        response = self.client.post(reverse("login"), {"username": self.user.username, "password": "Legacy-password-123!"})
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(identify_hasher(self.user.password).algorithm, "argon2")

    @override_settings(SESSION_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True)
    def test_cookie_flags_and_logout_invalidation(self):
        response = self.client.post(reverse("login"), {"username": self.user.username, "password": "Unrelated-long-passphrase-2026!"}, secure=True)
        cookie = response.cookies[settings.SESSION_COOKIE_NAME]
        self.assertTrue(cookie["secure"])
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        self.assertLessEqual(self.client.session.get_expiry_age(), 8 * 3600)
        csrf = response.cookies[settings.CSRF_COOKIE_NAME]
        self.assertTrue(csrf["secure"])
        self.assertTrue(csrf["httponly"])
        old_session = cookie.value
        self.assertEqual(self.client.get(reverse("logout"), secure=True).status_code, 405)
        self.assertEqual(self.client.post(reverse("logout"), secure=True).status_code, 302)
        other = Client()
        other.cookies[settings.SESSION_COOKIE_NAME] = old_session
        self.assertEqual(other.get(reverse("dashboard"), secure=True).status_code, 302)

    def test_csrf_rejects_missing_token_and_foreign_origin(self):
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.user)
        self.assertEqual(c.post(reverse("event_add"), {"name": "Blocked"}).status_code, 403)
        page = c.get(reverse("event_add"))
        import re
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page.content.decode()).group(1)
        self.assertEqual(c.post(reverse("event_add"), {"name": "Blocked", "csrfmiddlewaretoken": token}, HTTP_ORIGIN="https://foreign.example").status_code, 403)
        self.assertEqual(c.post(reverse("event_add"), {"name": "Allowed", "csrfmiddlewaretoken": token}).status_code, 302)
        self.assertEqual(Event.objects.filter(owner=self.user).count(), 1)

    def test_headers_and_no_cross_origin_read_permission(self):
        response = self.client.get(reverse("home"), HTTP_ORIGIN="https://foreign.example")
        csp = response["Content-Security-Policy"]
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("unsafe-eval", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "same-origin")
        self.assertNotIn("Access-Control-Allow-Origin", response)
        self.client.force_login(self.user)
        self.assertIn("no-store", self.client.get(reverse("dashboard"))["Cache-Control"])

    def test_admin_denies_password_only_sessions_and_non_staff(self):
        self.assertIn("no-store", self.client.get(reverse("admin:login"))["Cache-Control"])
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
        self.user.is_staff = self.user.is_superuser = True
        self.user.save()
        # A normal site login still cannot enter any admin view.
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
        self.assertEqual(self.client.get(reverse("admin:auth_user_changelist")).status_code, 302)

    def test_admin_requires_valid_otp_and_rejects_replay(self):
        self.user.is_staff = self.user.is_superuser = True
        self.user.save()
        device = TOTPDevice.objects.create(user=self.user, name="test", confirmed=True)
        code = str(totp(device.bin_key)).zfill(6)
        credentials = {"username": self.user.username, "password": "Unrelated-long-passphrase-2026!", "otp_device": device.persistent_id, "otp_token": code}
        self.assertEqual(self.client.post(reverse("admin:login"), credentials).status_code, 302)
        self.assertEqual(self.client.session[DEVICE_ID_SESSION_KEY], device.persistent_id)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:auth_user_changelist")).status_code, 200)
        with self.assertLogs("trunemo.security", level="INFO") as logs:
            denied = Client().post(reverse("admin:login"), credentials)
        self.assertEqual(denied.status_code, 200)
        self.assertNotIn(DEVICE_ID_SESSION_KEY, denied.wsgi_request.session)
        self.assertIn("otp_verification_failed", " ".join(logs.output))
        self.assertIn("admin_request", " ".join(logs.output))

    def test_admin_otp_setup_requires_confirmation(self):
        self.user.is_staff = True
        self.user.save()
        output = StringIO()
        call_command("setup_admin_otp", self.user.username, stdout=output, stderr=StringIO())
        self.assertIn("otpauth://", output.getvalue())
        device = TOTPDevice.objects.get(user=self.user)
        self.assertFalse(device.confirmed)
        with patch("security.management.commands.setup_admin_otp.getpass", return_value=str(totp(device.bin_key)).zfill(6)):
            call_command("setup_admin_otp", self.user.username, confirm=True, stdout=StringIO())
        device.refresh_from_db()
        self.assertTrue(device.confirmed)

    @override_settings(SECURITY_RATE_LIMITS={"global": (100, 60), "login": (2, 300), "signup": (1, 3600), "password_reset": (1, 3600)})
    def test_login_limit_is_shared_across_clients_and_ip_changes(self):
        payload = {"username": self.user.username, "password": "wrong"}
        self.assertEqual(Client().post(reverse("login"), payload, REMOTE_ADDR="192.0.2.1").status_code, 200)
        self.assertEqual(Client().post(reverse("login"), payload, REMOTE_ADDR="192.0.2.2").status_code, 200)
        blocked = Client().post(reverse("admin:login"), payload, REMOTE_ADDR="192.0.2.3")
        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(int(blocked["Retry-After"]), 0)
        self.assertIn("Content-Security-Policy", blocked)
        self.assertFalse(RateLimitCounter.objects.filter(key__contains=self.user.username).exists())

    @override_settings(SECURITY_RATE_LIMITS={"global": (100, 60), "login": (1, 300), "signup": (1, 3600), "password_reset": (1, 3600)})
    def test_login_ip_limit_and_signup_limit(self):
        self.assertEqual(self.client.post(reverse("login"), {"username": "one", "password": "bad"}).status_code, 200)
        self.assertEqual(self.client.post(reverse("login"), {"username": "two", "password": "bad"}).status_code, 429)
        self.assertEqual(self.client.post(reverse("signup"), {}).status_code, 200)
        self.assertEqual(self.client.post(reverse("signup"), {}).status_code, 429)

    @override_settings(SECURITY_RATE_LIMITS={"global": (1, 60)})
    def test_global_limit_covers_public_and_authenticated_pages_but_not_health(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("profile")).status_code, 429)
        self.assertEqual(self.client.get(reverse("health")).status_code, 200)
        self.assertEqual(self.client.post(reverse("health")).status_code, 405)
        self.assertEqual(Client(REMOTE_ADDR="192.0.2.10").get(reverse("home")).status_code, 200)

    def test_expired_quota_opens_new_window_and_cleanup_preserves_active(self):
        now = timezone.now()
        self.assertTrue(consume("test", "identity", 1, 60, now)[0])
        self.assertFalse(consume("test", "identity", 1, 60, now)[0])
        self.assertTrue(consume("test", "identity", 1, 60, now + timedelta(seconds=61))[0])
        RateLimitCounter.objects.create(key="expired", expires_at=now - timedelta(seconds=1))
        call_command("prune_security_counters", stdout=StringIO())
        self.assertFalse(RateLimitCounter.objects.filter(key="expired").exists())
        self.assertTrue(RateLimitCounter.objects.exists())

    def test_rate_store_failure_is_closed_and_health_remains_available(self):
        with patch("security.middleware.consume", side_effect=OperationalError("test outage")):
            self.assertEqual(self.client.get(reverse("home")).status_code, 503)
            self.assertEqual(self.client.get(reverse("health")).status_code, 200)

    def test_untrusted_forwarded_headers_do_not_change_client_identity(self):
        request = RequestFactory().get("/", REMOTE_ADDR="192.0.2.1", HTTP_X_FORWARDED_FOR="198.51.100.1", HTTP_CF_CONNECTING_IP="198.51.100.2")
        self.assertEqual(client_ip(request), "192.0.2.1")
        with override_settings(SECURITY_CLIENT_IP_HEADER="HTTP_CF_CONNECTING_IP"):
            self.assertEqual(client_ip(request), "198.51.100.2")
            request.META["HTTP_CF_CONNECTING_IP"] = "invalid,spoofed"
            self.assertEqual(client_ip(request), "192.0.2.1")

    def test_failed_login_and_access_denial_logs_exclude_credentials(self):
        with self.assertLogs("trunemo.security", level="INFO") as logs:
            self.client.post(reverse("login"), {"username": self.user.username, "password": "do-not-log-this-password"})
            self.client.force_login(self.user)
            self.client.get(reverse("event_detail", args=[9999]))
        lines = " ".join(logs.output)
        self.assertIn("login_failed", lines)
        self.assertIn("access_denied", lines)
        self.assertNotIn("do-not-log-this-password", lines)
        self.assertNotIn(self.user.username, lines)

    def test_user_text_is_escaped_in_html_and_never_becomes_excel_formula(self):
        payload = '<img src=x onerror="alert(1)">'
        event = Event.objects.create(owner=self.user, name="=1+1", venue="=1+1", notes="=1+1")
        group = GuestGroup.objects.create(event=event, name="=1+1", notes=payload)
        guest = Guest.objects.create(group=group, name="=1+1")
        gift = Gift.objects.create(group=group, description=payload)
        Payment.objects.create(gift=gift, payer=guest, amount=1, method="cash")
        self.client.force_login(self.user)
        html = self.client.get(reverse("event_detail", args=[event.pk]))
        self.assertNotContains(html, payload)
        for route in ("guest_export", "event_export"):
            response = self.client.get(reverse(route, args=[event.pk]))
            workbook = load_workbook(BytesIO(b"".join(response.streaming_content)))
            for sheet in workbook:
                for row in sheet:
                    for cell in row:
                        if cell.value == "=1+1":
                            self.assertEqual(cell.data_type, "s")
                        if cell.data_type == "f":
                            self.assertTrue(cell.value.startswith(("=SUMIFS(", "=SUM(", "=COUNTIFS(")))

    def test_bad_host_and_external_login_redirect_are_rejected(self):
        self.assertEqual(self.client.get(reverse("home"), HTTP_HOST="foreign.example").status_code, 400)
        response = self.client.post(reverse("login"), {"username": self.user.username, "password": "Unrelated-long-passphrase-2026!", "next": "https://foreign.example/"})
        self.assertEqual(response["Location"], reverse("dashboard"))
