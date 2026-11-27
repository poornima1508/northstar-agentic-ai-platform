"""Dedicated read-only PostgreSQL connection for finance investigation."""

import os

import psycopg

from backend.app.database import load_db_config


def get_finance_reader_connection():
    """Open a restricted, read-only finance investigation transaction."""

    environment = os.environ.get("NORTHSTAR_ENV", "development")

    if environment not in {"development", "test", "production"}:
        raise ValueError("Unsupported NORTHSTAR_ENV environment.")
    config = load_db_config() if environment != "production" else {}

    def setting(name):
        value = os.environ.get(name)
        if value:
            return value
        if environment != "production":
            return config.get(name)
        return None

    user = setting("FINANCE_READER_DB_USER")
    password = setting("FINANCE_READER_DB_PASSWORD")
    database = setting("FINANCE_READER_DB_NAME")
    host = setting("DB_HOST")
    port = setting("DB_PORT")

    if not all((user, password, database, host, port)):
        raise ValueError(
            "Finance Reader requires explicit database configuration."
        )

    if user != "northstar_finance_reader_login":
        raise ValueError(
            "Finance Reader requires the dedicated login account."
        )

    expected_database = (
        "northstar_finance"
        if environment == "production"
        else "northstar_finance_test"
    )

    if database != expected_database:
        raise ValueError(
            "Finance Reader database does not match the environment."
        )

    connection = psycopg.connect(
        host=host,
        port=port,
        dbname=database,
        user=user,
        password=password,
        connect_timeout=5,
    )

    try:
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute("SET LOCAL ROLE northstar_finance_reader")
    except Exception:
        connection.rollback()
        connection.close()
        raise

    return connection
