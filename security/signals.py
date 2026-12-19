from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver
from django_otp.forms import otp_verification_failed

from .audit import record


@receiver(user_login_failed, dispatch_uid="trunemo.failed_login")
def failed_login(sender, request, **kwargs):
    record("login_failed", request)


@receiver(user_logged_in, dispatch_uid="trunemo.login")
def logged_in(sender, request, user, **kwargs):
    record("login_succeeded", request, user_id=user.pk)


@receiver(user_logged_out, dispatch_uid="trunemo.logout")
def logged_out(sender, request, user, **kwargs):
    record("logout", request, user_id=user.pk if user else None)


@receiver(otp_verification_failed, dispatch_uid="trunemo.failed_otp")
def failed_otp(sender, **kwargs):
    # The upstream signal does not include a request. Never log its token.
    record("otp_verification_failed")
