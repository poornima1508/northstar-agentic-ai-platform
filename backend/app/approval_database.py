
"""Dedicated database connection for isolated approval execution."""

import os

import psycopg

from backend.app.database import load_db_config


def get_approval_connection():
    """Connect with the dedicated login and assume the restricted role."""

    environment = os.environ.get("NORTHSTAR_ENV", "development")

    if environment not in {"development", "test", "production"}:
        raise ValueError("Unsupported NORTHSTAR_ENV environment.")

    user = os.environ.get("APPROVAL_DB_USER")
    password = os.environ.get("APPROVAL_DB_PASSWORD")
    database = os.environ.get("APPROVAL_DB_NAME")

    if not user or not password or not database:
        raise ValueError(
            "Approval executor requires explicit database credentials."
        )

    if environment == "production":

        if user != "northstar_approval_login":
            raise ValueError(
                "Production approval executor requires the dedicated login."
            )

        if database != "northstar_finance":
            raise ValueError(
                "Production approval executor requires northstar_finance."
            )

        executor_role = "northstar_approval_executor"

    elif environment == "test":

        if user != "northstar_approval_test_login":
            raise ValueError(
                "Test approval executor requires the isolated test login."
            )

        if database != "northstar_finance_test":
            raise ValueError(
                "Test approval executor requires northstar_finance_test."
            )

        executor_role = "northstar_approval_test_executor"

    else:

        if user != "northstar_approval_login":
            raise ValueError(
                "Approval executor requires the dedicated login account."
            )

        if database != "northstar_finance_test":
            raise ValueError(
                "Non-production approval executor must use the test database."
            )

        executor_role = "northstar_approval_executor"

    # Production must use explicit container networking configuration.
    if environment == "production":

        host = os.environ.get("DB_HOST")
        port = os.environ.get("DB_PORT")

        if not host or not port:
            raise ValueError(
                "Production requires explicit DB_HOST and DB_PORT."
            )

    else:

        config = load_db_config()

        if environment == "test":
            host = os.environ.get("DB_HOST") or config["DB_HOST"]
            port = os.environ.get("DB_PORT") or config["DB_PORT"]

        else:
            host = config["DB_HOST"]
            port = config["DB_PORT"]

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
            cursor.execute("SET LOCAL ROLE " + executor_role)

    except Exception:
        connection.rollback()
        connection.close()
        raise

    return connection
