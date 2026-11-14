"""Dedicated database connection for isolated approval execution."""

import os

import psycopg

from backend.app.database import load_db_config


def get_approval_connection():
    """Connect with the dedicated login and assume the restricted role."""

    config = load_db_config()

    user = os.environ.get("APPROVAL_DB_USER")
    password = os.environ.get("APPROVAL_DB_PASSWORD")
    database = os.environ.get("APPROVAL_DB_NAME")

    if not user or not password or not database:
        raise ValueError(
            "Approval executor requires explicit database credentials."
        )

    if user != "northstar_approval_login":
        raise ValueError(
            "Approval executor requires the dedicated login account."
        )

    environment = os.environ.get("NORTHSTAR_ENV")

    if environment == "production":
        if database != "northstar_finance":
            raise ValueError(
                "Production approval executor requires northstar_finance."
            )
    elif database != "northstar_finance_test":
        raise ValueError(
            "Non-production approval executor must use the test database."
        )

    connection = psycopg.connect(
        host=config["DB_HOST"],
        port=config["DB_PORT"],
        dbname=database,
        user=user,
        password=password,
        connect_timeout=5,
    )

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SET LOCAL ROLE northstar_approval_executor"
            )
    except Exception:
        connection.rollback()
        connection.close()
        raise

    return connection
