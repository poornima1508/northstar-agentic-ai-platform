"""Run Northstar's live multi-agent integration test against the isolated test DB."""

import os
import subprocess
import sys
from pathlib import Path

import psycopg


ROOT = Path(__file__).resolve().parents[1]
TEST_DB = "northstar_finance_test"
API_USER = "northstar_api_login"
READER_USER = "northstar_finance_reader_login"
TEST_FILE = "backend/tests/test_multi_agent_live_end_to_end.py"


def load_config():
    path = ROOT / ".env"
    if not path.is_file():
        raise RuntimeError("Missing .env configuration.")

    config = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        config[key.strip()] = value.strip().strip("'\"")

    return config


def verify_identity(host, port, user, password):
    with psycopg.connect(
        host=host,
        port=port,
        dbname=TEST_DB,
        user=user,
        password=password,
        connect_timeout=5,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), session_user")
            actual = cursor.fetchone()

    if actual != (TEST_DB, user):
        raise RuntimeError("Database identity verification failed.")

    print(f"PASS: Verified {user} on {TEST_DB}.", flush=True)


def main():
    config = load_config()

    password_file = ROOT / ".api_login_password"
    if not password_file.is_file():
        raise RuntimeError("Restricted API password file is missing.")

    api_password = password_file.read_text(encoding="utf-8").strip()

    required = (
        "DB_HOST",
        "DB_PORT",
        "FINANCE_READER_DB_NAME",
        "FINANCE_READER_DB_USER",
        "FINANCE_READER_DB_PASSWORD",
    )

    if not api_password or any(not config.get(key) for key in required):
        raise RuntimeError("Required test credentials are missing.")

    if (
        config["FINANCE_READER_DB_NAME"] != TEST_DB
        or config["FINANCE_READER_DB_USER"] != READER_USER
    ):
        raise RuntimeError("Finance Reader test configuration mismatch.")

    host = config["DB_HOST"]
    port = config["DB_PORT"]

    verify_identity(host, port, API_USER, api_password)
    verify_identity(
        host,
        port,
        READER_USER,
        config["FINANCE_READER_DB_PASSWORD"],
    )

    environment = os.environ.copy()
    environment.update(
        {
            "NORTHSTAR_ENV": "test",
            "DB_HOST": host,
            "DB_PORT": port,
            "DB_NAME": TEST_DB,
            "DB_USER": API_USER,
            "DB_PASSWORD": api_password,
            "FINANCE_READER_DB_NAME": TEST_DB,
            "FINANCE_READER_DB_USER": READER_USER,
            "FINANCE_READER_DB_PASSWORD": config["FINANCE_READER_DB_PASSWORD"],
            "NORTHSTAR_RUN_LIVE_GRAPH_TESTS": "1",
        }
    )

    print("Starting isolated live multi-agent integration test...", flush=True)

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            TEST_FILE,
            "-v",
            "-s",
        ],
        cwd=ROOT,
        env=environment,
        check=False,
    )

    print(f"Live integration test exit code: {result.returncode}")
    return result.returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError, RuntimeError, psycopg.Error) as error:
        print(
            f"STOP: Live integration runner failed ({type(error).__name__}).",
            file=sys.stderr,
        )
        sys.exit(1)
