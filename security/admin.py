from django_otp.admin import OTPAdminSite


class SecureAdminSite(OTPAdminSite):
    """All admin views require an active staff user AND a verified OTP device."""

    site_header = "Trunemo administration"
