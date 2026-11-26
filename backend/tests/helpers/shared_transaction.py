"""Shared rollback-only transaction for PostgreSQL integration tests."""

from contextlib import contextmanager

from backend.tests.helpers.rollback_connection import RollbackOnlyConnection


class SharedTestTransaction:
    """Share one test transaction without allowing service commits."""

    def __init__(self):
        self._wrapper = RollbackOnlyConnection()
        self._connection = self._wrapper._connection
        self._active = False

    def __enter__(self):
        if self._active:
            raise RuntimeError("Transaction is already active.")

        self._active = True
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self._active = False

        try:
            if not self._connection.closed:
                self._connection.rollback()
        finally:
            self._connection.close()

        return False

    @contextmanager
    def get_connection(self):
        """Provide a connection without committing or closing it."""

        if not self._active or self._connection.closed:
            raise RuntimeError("Shared test transaction is not active.")

        yield self._connection

    def cursor(self):
        if not self._active or self._connection.closed:
            raise RuntimeError("Shared test transaction is not active.")

        return self._connection.cursor()
