
import os
from pathlib import Path

import psycopg


def load_db_config() -> dict:
    """Load local database settings without exposing credentials."""
    project_root = Path(__file__).resolve().parents[2]
    env_file = project_root / ".env"
    config = {}

    with env_file.open(encoding="utf-8") as file:
        for line in file:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            key, value = line.split("=", 1)
            config[key.strip()] = value.strip()

    return config


def get_connection():
    """Create a PostgreSQL connection using environment-specific configuration."""

    environment = os.environ.get("NORTHSTAR_ENV", "development")

    if environment not in {"development", "test", "production"}:
        raise ValueError("Unsupported NORTHSTAR_ENV environment.")

    override_user = os.environ.get("DB_USER")
    override_password = os.environ.get("DB_PASSWORD")

    if environment == "production":
        if not override_user or not override_password or not os.environ.get("DB_NAME"):
            raise ValueError(
                "Production requires explicit DB_USER, DB_PASSWORD, and DB_NAME"
            )

        if os.environ.get("DB_NAME") != "northstar_finance":
            raise ValueError(
                "Production requires the approved database northstar_finance"
            )

        if override_user == "northstar_admin":
            raise ValueError(
                "Administrator database credentials are forbidden in production"
            )

        if override_user != "northstar_api_login":
            raise ValueError(
                "Production requires the approved restricted API database account"
            )

        config = {}

    else:
        config = load_db_config()

    if override_user and not override_password:
        raise ValueError(
            "DB_PASSWORD must be provided when DB_USER is overridden"
        )

    if environment == "production":
        host = os.environ.get("DB_HOST")
        port = os.environ.get("DB_PORT")

        if not host or not port:
            raise ValueError(
                "Production requires explicit DB_HOST and DB_PORT"
            )

    elif environment == "test":
        host = os.environ.get("DB_HOST") or config["DB_HOST"]
        port = os.environ.get("DB_PORT") or config["DB_PORT"]

    else:
        host = config["DB_HOST"]
        port = config["DB_PORT"]

    return psycopg.connect(
        host=host,
        port=port,
        dbname=os.environ.get("DB_NAME") or config.get("DB_NAME"),
        user=override_user or config["DB_USER"],
        password=override_password or config["DB_PASSWORD"],
        connect_timeout=5,
    )
