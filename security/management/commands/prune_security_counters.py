from django.core.management.base import BaseCommand
from django.utils import timezone

from security.models import RateLimitCounter


class Command(BaseCommand):
    help = "Delete expired rate-limit counters; run daily with clearsessions."

    def handle(self, **options):
        count, _ = RateLimitCounter.objects.filter(expires_at__lte=timezone.now()).delete()
        self.stdout.write(f"Removed {count} expired counters.")
