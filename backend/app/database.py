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
    """Create a PostgreSQL connection using local configuration."""
    config = load_db_config()

    return psycopg.connect(
        host=config["DB_HOST"],
        port=config["DB_PORT"],
        dbname=os.environ.get("DB_NAME") or config["DB_NAME"],
        user=os.environ.get("DB_USER") or config["DB_USER"],
        password=os.environ.get("DB_PASSWORD") or load_db_config()["DB_PASSWORD"],
        connect_timeout=5,
    )
