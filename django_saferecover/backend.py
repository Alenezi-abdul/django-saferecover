"""
A saferecover storage backend that uses Django's own database connection.
It works on the project's database (PostgreSQL recommended; SQLite for dev).

On PostgreSQL the lock is per account (advisory lock), so other users never
wait and many servers / workers are safe. On SQLite it relies on one atomic
transaction, which is fine for a single-process dev server only.
"""

from contextlib import contextmanager

from django.db import connection, transaction

from ._core import _Backend


class _DjangoTx:
    def __init__(self, backend):
        self.b = backend

    def _conv(self, sql):
        # Django's SQLite backend uses ? ; others use %s
        return sql if connection.vendor == "sqlite" else sql.replace("?", "%s")

    def q(self, sql, params=()):
        with connection.cursor() as cur:
            cur.execute(self._conv(sql), tuple(params))
            return cur.fetchall() if cur.description else []

    def one(self, sql, params=()):
        rows = self.q(sql, params)
        return rows[0] if rows else None

    def lock_account(self, user_id):
        if connection.vendor == "postgresql":
            self.q("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))",
                   ("saferecover:" + str(user_id),))


class DjangoBackend(_Backend):
    """Uses django.db.connection. Tables are created on first use with
    CREATE TABLE IF NOT EXISTS, so no migration is required."""

    @property
    def real_type(self):
        return "REAL" if connection.vendor == "sqlite" else "DOUBLE PRECISION"

    @property
    def for_update(self):
        return "" if connection.vendor == "sqlite" else " FOR UPDATE"

    @property
    def skip_locked(self):
        return "" if connection.vendor == "sqlite" else " FOR UPDATE SKIP LOCKED"

    @contextmanager
    def tx(self):
        with transaction.atomic():
            yield _DjangoTx(self)
