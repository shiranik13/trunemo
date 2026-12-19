from getpass import getpass

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django_otp.plugins.otp_totp.models import TOTPDevice

from security.audit import record


class Command(BaseCommand):
    help = "Provision or confirm an administrator's authenticator in a trusted server shell."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--confirm", action="store_true")

    @transaction.atomic
    def handle(self, username, confirm=False, **options):
        try:
            user = get_user_model().objects.get(username=username, is_active=True, is_staff=True)
        except get_user_model().DoesNotExist as error:
            raise CommandError("An active staff account with that username is required.") from error
        if confirm:
            device = TOTPDevice.objects.select_for_update().filter(user=user, name="admin-authenticator", confirmed=False).first()
            if device is None:
                raise CommandError("No pending authenticator. Start setup without --confirm.")
            token = getpass("Authenticator code (hidden): ")
            if not device.verify_token(token):
                # Persist upstream OTP throttling state even on a failed attempt.
                self.stderr.write("Invalid or throttled code. Wait before trying again.")
                return
            device.confirmed = True
            device.save(update_fields=["confirmed"])
            record("admin_otp_confirmed", user_id=user.pk)
            self.stdout.write(self.style.SUCCESS("Authenticator confirmed. Use /admin/login/ with your password and code."))
            return
        if TOTPDevice.objects.filter(user=user, confirmed=True).exists():
            raise CommandError("This account already has an authenticator. Use the documented recovery process.")
        device, _ = TOTPDevice.objects.get_or_create(user=user, name="admin-authenticator", confirmed=False)
        record("admin_otp_setup_started", user_id=user.pk)
        self.stderr.write("Sensitive setup URI: import into your authenticator. Do not paste it in chat, logs, or Git.")
        self.stdout.write(device.config_url)
        self.stdout.write("Then run this command again with --confirm.")
