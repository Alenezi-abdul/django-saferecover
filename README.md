# django-saferecover

Account recovery that is **safe by default**, for Django.

Most "forgot password" flows turn protections on one by one, and a mistake
in any of them is an account-takeover bug (the race condition from the
LinkedIn post is one example). django-saferecover turns all of them on at
once:

1. A fresh random code per request, stored only as a hash, bound to one
   account, single use, short expiry.
2. One recovery per account at a time — a database lock, so parallel
   requests can't race (per-account advisory lock on PostgreSQL).
3. If the account has a trusted device (passkey / phone), it must approve.
4. Without a trusted device, the new password waits (default 24h), and the
   owner gets a "This wasn't me" link that cancels everything.
5. After the reset: all sessions end, and email / payment changes freeze
   for 24h (`get_recover().is_frozen(user_id)`).

Plus: the new password is checked at reset time (min length, common /
leaked passwords, must not contain the email name), and reset requests and
code attempts are rate-limited per IP as well as per account. The ready-made
views read the client IP (set it from your proxy header if you run behind one).

The new password is stored in Django's own format (`make_password`), so
normal login keeps working. The plain password is never stored, not even
during the waiting period.

## Install

```
pip install django-saferecover
pip install "django-saferecover[postgres]"   # PostgreSQL (recommended)
```

Add the app and (optionally) the ready-made views:

```python
# settings.py
INSTALLED_APPS += ["django_saferecover"]

SAFERECOVER = {
    "wait_without_device": 24 * 3600,
    "freeze_after_reset": 24 * 3600,
}
```

```python
# urls.py
urlpatterns += [path("recover/", include("django_saferecover.urls"))]
```

Run the waiting-period worker every few minutes (cron / Task Scheduler):

```
python manage.py saferecover_run_due
```

## Use from your own code / API

```python
from django_saferecover import get_recover, RecoveryError

sr = get_recover()
sr.request_reset(email)                       # emails a code
sr.confirm(request_id, code, new_password)    # starts wait or device approval
sr.cancel(cancel_token)                        # "This wasn't me"
sr.is_frozen(user_id)                          # check before email/payment change
```

## Freeze sensitive changes

Before you let a user change email, phone or payment details:

```python
if get_recover().is_frozen(str(request.user.pk)):
    return HttpResponseForbidden("Locked for 24h after a password reset.")
```

## Test

```
cd tests
python -m django test --settings=settings -v2        # SQLite (dev)
set DATABASE_URL=postgres                             # then on PostgreSQL
python -m django test --settings=settings -v2
```

The per-account race test runs on PostgreSQL. The full race proof lives in
the standalone library's own 33-test suite.

## Status

Not yet security-audited. Review before production use.
Apache License 2.0. Copyright (c) 2026 Abdulaziz Jadeer.
