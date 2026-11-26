"""Rollback-only PostgreSQL connection for isolated integration tests."""

from backend.app import database


class RollbackOnlyConnection:
    """Expose a real connection but never commit its transaction."""

    def __init__(self, before_rollback=None):
        import psycopg

        self._before_rollback = before_rollback

        config = database.load_db_config()

        self._connection = psycopg.connect(
            host=config["DB_HOST"],
            port=config["DB_PORT"],
            dbname="northstar_finance_test",
            user=config["DB_USER"],
            password=config["DB_PASSWORD"],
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
