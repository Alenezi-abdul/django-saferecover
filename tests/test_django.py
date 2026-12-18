"""
Tests for django-saferecover. Run:

    cd tests
    python -m django test --settings=settings -v2

On SQLite (default) the concurrency test is skipped (SQLite dev only).
On PostgreSQL it runs:  set DATABASE_URL=postgres  first.
"""

import os
import re
import threading
import unittest

import django
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core import mail
from django.test import TransactionTestCase

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
django.setup()

from django_saferecover import get_recover, RecoveryError  # noqa: E402
import django_saferecover.integration as integ               # noqa: E402

IS_PG = settings.DATABASES["default"]["ENGINE"].endswith("postgresql")


def codes_for(email):
    out = []
    for m in mail.outbox:
        if email in m.to:
            rid = re.search(r"Request: (\w+)", m.body)
            code = re.search(r"Code: (\d+)", m.body)
            cancel = re.search(r"Cancel: (\S+)", m.body)
            if rid and code:
                out.append((rid.group(1), code.group(1),
                            cancel.group(1) if cancel else None))
    return out


class DjangoFlow(TransactionTestCase):
    def setUp(self):
        integ._INSTANCE = None               # rebuild per test
        mail.outbox = []
        User = get_user_model()
        User._default_manager.all().delete()
        self.User = User
        self.victim = User._default_manager.create_user(
            username="victim", email="victim@test.com", password="OldPass123")
        self.attacker = User._default_manager.create_user(
            username="attacker", email="attacker@test.com", password="AttPass123")
        self.sr = get_recover()
        self.sr.cfg.wait_without_device = 1   # short wait for tests

    def test_full_reset_then_login(self):
        self.sr.request_reset("victim@test.com")
        rid, code, _ = codes_for("victim@test.com")[0]
        self.sr.confirm(rid, code, "BrandNew999")
        # waiting: password not changed yet
        self.assertIsNone(authenticate(username="victim", password="BrandNew999"))
        self.sr.cfg.wait_without_device = -1  # make it due
        import django_saferecover.integration as i
        # re-confirm not needed; just run due with apply_at in the past
        self._force_due()
        self.assertEqual(self.sr.run_due(), 1)
        u = authenticate(username="victim", password="BrandNew999")
        self.assertIsNotNone(u)

    def _force_due(self):
        from django.db import connection
        with connection.cursor() as c:
            c.execute("UPDATE requests SET apply_at = 0 WHERE state='waiting_time'")

    def test_attacker_code_cannot_reset_victim(self):
        self.sr.request_reset("victim@test.com")
        self.sr.request_reset("attacker@test.com")
        v_rid = codes_for("victim@test.com")[0][0]
        a_code = codes_for("attacker@test.com")[0][1]
        with self.assertRaises(RecoveryError):
            self.sr.confirm(v_rid, a_code, "hacked999")

    def test_this_wasnt_me_cancels(self):
        self.sr.request_reset("victim@test.com")
        rid, code, cancel = codes_for("victim@test.com")[0]
        self.sr.confirm(rid, code, "hacked999")
        self.assertTrue(self.sr.cancel(cancel))
        self._force_due()
        self.sr.run_due()
        self.assertIsNone(authenticate(username="victim", password="hacked999"))

    def test_freeze_after_reset(self):
        self.sr.request_reset("victim@test.com")
        rid, code, _ = codes_for("victim@test.com")[0]
        self.sr.confirm(rid, code, "BrandNew999")
        self._force_due()
        self.sr.run_due()
        self.assertTrue(self.sr.is_frozen(str(self.victim.pk)))

    def test_password_not_stored_plain(self):
        self.sr.request_reset("victim@test.com")
        rid, code, _ = codes_for("victim@test.com")[0]
        self.sr.confirm(rid, code, "PlainSecret42")
        from django.db import connection
        with connection.cursor() as c:
            c.execute("SELECT new_hash FROM requests WHERE id=%s"
                      if IS_PG else "SELECT new_hash FROM requests WHERE id=?", [rid])
            stored = c.fetchone()[0]
        self.assertNotIn("PlainSecret42", stored or "")

    @unittest.skipUnless(IS_PG, "concurrency test needs PostgreSQL")
    def test_30_requests_same_moment_one_code(self):
        gate = threading.Barrier(30)

        def go(i):
            from django.db import connection
            gate.wait()
            self.sr.request_reset("victim@test.com")
            connection.close()

        ts = [threading.Thread(target=go, args=(i,)) for i in range(30)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(len(codes_for("victim@test.com")), 1)


if __name__ == "__main__":
    unittest.main()
