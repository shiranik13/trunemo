import ipaddress
import json
import logging

from django.conf import settings
from django.utils.crypto import salted_hmac


logger = logging.getLogger("trunemo.security")


def client_ip(request):
    # Only enable a forwarded header behind a proxy that overwrites it.
    # The Render production settings use Cloudflare's single-address header.
    header = settings.SECURITY_CLIENT_IP_HEADER
    candidates = [request.META.get(header, "")] if header else []
    candidates.append(request.META.get("REMOTE_ADDR", ""))
    for address in candidates:
        try:
            return str(ipaddress.ip_address(address.strip()))
        except ValueError:
            continue
    return "unknown"


def digest(value):
    return salted_hmac("trunemo.security", value, algorithm="sha256").hexdigest()


def record(event, request=None, **fields):
    entry = {"event": event, **fields}
    if request is not None:
        user = getattr(request, "user", None)
        match = getattr(request, "resolver_match", None)
        entry.update(
            actor_id=user.pk if user is not None and user.is_authenticated else None,
            client=digest(client_ip(request)),
            route=match.view_name if match else None,
            method=request.method,
        )
    # No credentials, tokens, query strings, submitted values, or raw usernames.
    logger.info(json.dumps(entry, ensure_ascii=True, sort_keys=True))
