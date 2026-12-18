"""
Wires saferecover into a Django project: it finds users, sends email,
sets the password in Django's own format, and ends sessions.

Settings you can set (all optional):

    SAFERECOVER = {
        "wait_without_device": 24 * 3600,   # seconds
        "freeze_after_reset": 24 * 3600,
        "code_ttl": 10 * 60,
        "max_requests_per_hour": 5,
        "max_wrong_codes": 5,
        "from_email": None,                 # defaults to DEFAULT_FROM_EMAIL
        "reset_url_name": None,             # a url name that takes ?request=&code=
        "cancel_url_name": "saferecover_cancel",
    }
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.mail import send_mail
from django.utils import timezone

from ._core import SafeRecover, Hooks, Config
from .backend import DjangoBackend

_INSTANCE = None


def _cfg():
    return getattr(settings, "SAFERECOVER", {}) or {}


def _from_email():
    return _cfg().get("from_email") or getattr(settings, "DEFAULT_FROM_EMAIL", None)


def _find_user_id(email):
    User = get_user_model()
    field = getattr(User, "EMAIL_FIELD", "email")
    u = User._default_manager.filter(**{field + "__iexact": email}).first()
    return str(u.pk) if u else None


def _set_password_hash(user_id, pw_hash):
    User = get_user_model()
    # pw_hash is already a Django-format hash (we used make_password), so
    # write it straight to the user. Changing it also invalidates other
    # sessions on their next request (Django's session auth hash).
    User._default_manager.filter(pk=user_id).update(password=pw_hash)


def _end_all_sessions(user_id):
    from django.contrib.sessions.models import Session
    now = timezone.now()
    for s in Session.objects.filter(expire_date__gte=now):
        if s.get_decoded().get("_auth_user_id") == str(user_id):
            s.delete()


def _send_email(to, subject, body):
    send_mail(subject, body, _from_email(), [to], fail_silently=False)


def get_recover():
    """Return a shared SafeRecover wired to Django. Built once."""
    global _INSTANCE
    if _INSTANCE is None:
        c = _cfg()
        config = Config(
            code_ttl=c.get("code_ttl", 10 * 60),
            wait_without_device=c.get("wait_without_device", 24 * 3600),
            freeze_after_reset=c.get("freeze_after_reset", 24 * 3600),
            max_requests_per_hour=c.get("max_requests_per_hour", 5),
            max_wrong_codes=c.get("max_wrong_codes", 5),
        )
        hooks = Hooks(
            find_user_id=_find_user_id,
            send_email=_send_email,
            set_password_hash=_set_password_hash,
            end_all_sessions=_end_all_sessions,
            hash_password=make_password,      # store in Django's format
        )
        _INSTANCE = SafeRecover(DjangoBackend(), hooks, config)
    return _INSTANCE
