"""Build the synthetic test database from the migrations and seeds in this repo.

For a new, empty PostgreSQL server only: it stops if the test database or any
Northstar role already exists, so it cannot change an existing setup.

    DB_HOST=127.0.0.1 DB_PORT=5432 DB_USER=... DB_PASSWORD=... \\
    FINANCE_READER_DB_PASSWORD=... python scripts/setup_test_database.py

APPROVAL_DB_PASSWORD and API_DB_PASSWORD are optional. Without them those two
logins are created but cannot sign in with a password.
"""

import os
import sys
from pathlib import Path

import psycopg
from psycopg import sql

DATABASE = "northstar_finance_test"
ROOT = Path(__file__).resolve().parents[1]
# Experimental, and a security test checks that it is not installed.
NOT_INSTALLED = {"008_controlled_approval_decisions.sql"}
# Migration 009 expects these to exist; the later migrations create the others.
ROLES_BEFORE_MIGRATIONS = """
    CREATE ROLE northstar_api_login LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
        NOINHERIT NOREPLICATION;
    CREATE ROLE northstar_approval_owner NOLOGIN NOSUPERUSER NOCREATEDB
        NOCREATEROLE NOINHERIT NOREPLICATION;
"""
LOGIN_PASSWORDS = {
    "northstar_finance_reader_login": "FINANCE_READER_DB_PASSWORD",
    "northstar_approval_test_login": "APPROVAL_DB_PASSWORD",
    "northstar_api_login": "API_DB_PASSWORD",
}


def connect(database: str) -> psycopg.Connection:
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=os.environ["DB_PORT"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        dbname=database,
        autocommit=True,
        connect_timeout=5,
    )


def run_file(path: Path) -> None:
    # Files made by pg_dump contain psql-only lines such as "\restrict".
    lines = path.read_text(encoding="utf-8").splitlines()
    script = "\n".join(line for line in lines if not line.startswith("\\"))
    # One connection per file: pg_dump files change session settings.
    with connect(DATABASE) as connection:
        connection.execute(script)
    print(f"applied {path.relative_to(ROOT)}")


def main() -> None:
    required = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD",
                "FINANCE_READER_DB_PASSWORD")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        sys.exit(f"Set these environment variables first: {', '.join(missing)}")

    with connect("postgres") as connection:
        existing = connection.execute(
            "SELECT datname FROM pg_database WHERE datname = %s "
            "UNION ALL SELECT rolname FROM pg_roles "
            "WHERE starts_with(rolname, 'northstar') AND rolname <> current_user",
            (DATABASE,),
        ).fetchall()
        if existing:
            names = ", ".join(name for (name,) in existing)
            sys.exit(f"Stopped, nothing changed. This server already has: {names}")
        connection.execute(
            sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DATABASE))
        )
        connection.execute(ROLES_BEFORE_MIGRATIONS)

    for folder in ("migrations", "seeds"):
        for path in sorted((ROOT / "db" / folder).glob("*.sql")):
            if path.name not in NOT_INSTALLED:
                run_file(path)

    with connect(DATABASE) as connection:
        for role, variable in LOGIN_PASSWORDS.items():
            password = os.environ.get(variable)
            if password:
                connection.execute(
                    sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                        sql.Identifier(role), sql.Literal(password)
                    )
                )
    print(f"{DATABASE} is ready")


if __name__ == "__main__":
    main()
