"""Run Northstar backend tests with separate database identities."""

import os
import subprocess
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
PASSWORD_FILE = ROOT / ".api_login_password"
TEST_DB = "northstar_finance_test"

RESTRICTED_TESTS = [
    "backend/tests/test_approval_postgres_permissions.py",
    "backend/tests/test_audit_postgres_permissions.py",
    "backend/tests/test_experimental_approval_function.py",
]


def load_env_file():
    if not ENV_FILE.is_file():
        raise RuntimeError(".env file is missing.")

    config = {}
    for line in ENV_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        value = value.strip().strip("'").strip('"')
        config[key.strip()] = value

    return config


def verify_connection(config, user, password):
    with psycopg.connect(
        host=config["DB_HOST"],
        port=config["DB_PORT"],
        dbname=TEST_DB,
        user=user,
        password=password,
        connect_timeout=5,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_database(), session_user"
            )
            database, account = cursor.fetchone()

    if database != TEST_DB or account != user:
        raise RuntimeError("Database identity verification failed.")

    print(f"PASS: Verified {account} on {database}.")


def run_tests(label, paths, environment):
    print(f"\n{'=' * 65}")
    print(label)
    print("=" * 65)

    result = subprocess.run(
        [sys.executable, "-m", "pytest", *paths, "-v"],
        cwd=ROOT,
        env=environment,
        check=False,
    )

    if result.returncode != 0:
        print(f"\nFAIL: {label}")
        return False

    print(f"\nPASS: {label}")
    return True


def main():
    config = load_env_file()

    for key in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD"):
        if not config.get(key):
            raise RuntimeError(f"Required .env setting missing: {key}")

    admin_user = config["DB_USER"]
    admin_password = config["DB_PASSWORD"]

    if admin_user == "northstar_api_login":
        raise RuntimeError(
            "Administrator test connection cannot use the restricted API account."
        )

    if not PASSWORD_FILE.is_file():
        raise RuntimeError("Restricted API password file is missing.")

    restricted_password = PASSWORD_FILE.read_text().strip()

    if not restricted_password:
        raise RuntimeError("Restricted API password file is empty.")

    print("\nNORTHSTAR BACKEND SECURITY TEST RUNNER")
    print("-" * 45)

    # Verify both identities before executing tests.
    verify_connection(config, admin_user, admin_password)
    verify_connection(
        config,
        "northstar_api_login",
        restricted_password,
    )

    # General suite: use .env credentials, but only against the test DB.
    admin_env = os.environ.copy()
    admin_env.pop("DB_USER", None)
    admin_env.pop("DB_PASSWORD", None)
    admin_env["DB_NAME"] = TEST_DB
    admin_env["NORTHSTAR_ENV"] = "test"

    general_passed = run_tests(
        "GENERAL BACKEND REGRESSION SUITE",
        ["backend/tests"],
        admin_env,
    )

    # Security-specific suite: authenticate as the restricted API account.
    restricted_env = os.environ.copy()
    restricted_env.update({
        "DB_NAME": TEST_DB,
        "DB_USER": "northstar_api_login",
        "DB_PASSWORD": restricted_password,
        "NORTHSTAR_ENV": "test",
    })

    security_passed = run_tests(
        "RESTRICTED DATABASE SECURITY TESTS",
        RESTRICTED_TESTS,
        restricted_env,
    )

    print(f"\n{'=' * 65}")
    print("FINAL NORTHSTAR TEST SUMMARY")
    print("=" * 65)
    print("General backend suite:", "PASS" if general_passed else "FAIL")
    print("Restricted security suite:", "PASS" if security_passed else "FAIL")

    if general_passed and security_passed:
        print("\nSUCCESS: All required test suites passed.")
        return 0

    print("\nFAILURE: Review the test output above.")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, RuntimeError, psycopg.Error) as error:
        print(f"\nSTOP: {error}", file=sys.stderr)
        sys.exit(1)
