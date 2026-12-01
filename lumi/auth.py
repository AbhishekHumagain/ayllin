"""Password-bound, expiring signed sessions for the single-owner local demo."""
import hashlib
import hmac
import secrets
import time
from .config import password

COOKIE = 'lumi_session'
MAX_AGE = 12 * 60 * 60


def credentials_valid(username, supplied):
    return (secrets.compare_digest(username.encode(), b'lumi') &
            secrets.compare_digest(supplied.encode(), password().encode()))


def signature(value):
    return hmac.new(password().encode(), ('lumi-session:' + value).encode(), hashlib.sha256).hexdigest()


def new_session():
    value = str(int(time.time())) + '.' + secrets.token_urlsafe(24)
    return value + '.' + signature(value)


def valid_session(token):
    try:
        stamp, nonce, signed = token.split('.')
        age = time.time() - int(stamp)
        return 0 <= age < MAX_AGE and bool(nonce) and secrets.compare_digest(signed, signature(stamp + '.' + nonce))
    except (ValueError, TypeError, AttributeError):
        return False
