"""Web Push for wickets. The signing key is generated once and kept in the database."""
import base64
import json
import logging
import re
from urllib.parse import urlparse

from cryptography.hazmat.primitives import serialization
from django.conf import settings
from py_vapid import Vapid01
from pywebpush import WebPushException, webpush

from .models import KeyValue, PushSubscription

log = logging.getLogger("match.push")
# Only real browser push services, so a subscription cannot make the server call arbitrary hosts.
PUSH_HOSTS = re.compile(r"^(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|web\.push\.apple\.com|[a-z0-9-]+\.notify\.windows\.com)$")


def valid_subscription(sub):
    try:
        url = urlparse(sub["endpoint"])
        return url.scheme == "https" and bool(PUSH_HOSTS.match(url.hostname or "")) and len(sub["endpoint"]) <= 600 \
            and bool(sub["keys"]["p256dh"] and sub["keys"]["auth"])
    except (KeyError, TypeError, AttributeError, ValueError):
        return False


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def keys():
    row = KeyValue.objects.filter(key="vapid").first()
    if not row:
        vapid = Vapid01()
        vapid.generate_keys()
        public = vapid.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        private = vapid.private_key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        row, _ = KeyValue.objects.get_or_create(key="vapid", defaults={"value": {"publicKey": _b64(public), "privateKey": _b64(private)}})
    return row.value


def send_wicket(ball):
    subs = list(PushSubscription.objects.filter(match_id_ref=ball["matchId"]))
    if not subs:
        return
    private = keys()["privateKey"]
    payload = json.dumps({"title": f"WICKET! {ball['battingTeam']} {ball['score']['runs']}/{ball['score']['wickets']}",
                          "body": f"{ball['wicket']['batter']} {ball['wicket']['type']} ({ball['score']['overs']} ov)",
                          "matchId": ball["matchId"]})
    for sub in subs:
        try:
            webpush(sub.data, payload, vapid_private_key=private, vapid_claims={"sub": settings.VAPID_SUBJECT}, ttl=60, timeout=5)
        except WebPushException as error:
            if error.response is not None and error.response.status_code in (404, 410):
                sub.delete()
        except Exception as error:  # one bad subscription must not stop the rest
            log.warning("push failed: %s", type(error).__name__)
