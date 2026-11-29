"""Rollback-only PostgreSQL connection for isolated integration tests."""

import os

from backend.app import database


class RollbackOnlyConnection:
    """Expose a real connection but never commit its transaction."""

    def __init__(self, before_rollback=None):
        import psycopg

        self._before_rollback = before_rollback


        if os.environ.get("NORTHSTAR_RUN_LIVE_GRAPH_TESTS") == "1":
            required = {
                "NORTHSTAR_ENV": "test",
                "DB_HOST": "127.0.0.1",
                "DB_PORT": "5434",
                "DB_NAME": "northstar_finance_test",
            }
            if any(os.environ.get(key) != value for key, value in required.items()):
                raise RuntimeError(
                    "Live graph test requires isolated PostgreSQL."
                )
            if not all(
                os.environ.get(key)
                for key in ("ROLLBACK_DB_USER", "ROLLBACK_DB_PASSWORD")
            ):
                raise RuntimeError(
                    "Live graph test requires explicit rollback credentials."
                )

        config = database.load_db_config()

        dbname = os.environ.get("DB_NAME") or "northstar_finance_test"
        if dbname != "northstar_finance_test":
            raise RuntimeError(
                "Rollback helper only permits the test database."
            )

        self._connection = psycopg.connect(
            host=os.environ.get("DB_HOST") or config["DB_HOST"],
            port=os.environ.get("DB_PORT") or config["DB_PORT"],
            dbname=dbname,
            user=os.environ.get("ROLLBACK_DB_USER") or config["DB_USER"],
            password=(
                os.environ.get("ROLLBACK_DB_PASSWORD")
                or config["DB_PASSWORD"]
            ),
            connect_timeout=5,
        )

        with self._connection.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            actual_database = cursor.fetchone()[0]

        if actual_database != "northstar_finance_test":
            self._connection.close()
            raise RuntimeError("Refusing to use a non-test database.")

    def __enter__(self):
        return self._connection

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            if exc_type is None and self._before_rollback is not None:
                self._before_rollback(self._connection)
        finally:
            try:
                self._connection.rollback()
            finally:
                self._connection.close()

        return False
