from django.db import models


class RateLimitCounter(models.Model):
    # Only a keyed digest is stored; no raw IP, username, or request data.
    key = models.CharField(max_length=64, primary_key=True)
    count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)
