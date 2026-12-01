"""Clean-database reproducibility test for the Northstar finance fixture."""

import json
import os
import subprocess
import uuid
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONTAINER = "northstar-postgres-isolated-test"
ADMIN_USER = "northstar_isolated_admin"
FIXTURE_PATH = (
    PROJECT_ROOT / "backend/tests/fixtures/live_finance_scenario.sql"
)

EXPECTED_COUNTS = {
    "suppliers": 1,
    "purchase_orders": 1,
    "purchase_order_lines": 2,
    "goods_receipts": 1,
    "goods_receipt_lines": 2,
    "supplier_invoices": 1,
    "supplier_invoice_lines": 2,
    "invoice_approval_requests": 0,
    "invoice_audit_events": 0,
}

COUNT_QUERY = """
SELECT json_build_object(
    'suppliers', (SELECT COUNT(*) FROM public.suppliers),
    'purchase_orders', (SELECT COUNT(*) FROM public.purchase_orders),
    'purchase_order_lines', (SELECT COUNT(*) FROM public.purchase_order_lines),
    'goods_receipts', (SELECT COUNT(*) FROM public.goods_receipts),
    'goods_receipt_lines', (SELECT COUNT(*) FROM public.goods_receipt_lines),
    'supplier_invoices', (SELECT COUNT(*) FROM public.supplier_invoices),
    'supplier_invoice_lines', (SELECT COUNT(*) FROM public.supplier_invoice_lines),
    'invoice_approval_requests',
        (SELECT COUNT(*) FROM public.invoice_approval_requests),
    'invoice_audit_events',
        (SELECT COUNT(*) FROM public.invoice_audit_events)
)::text;
"""


def run_psql(database, sql, *, tuples_only=False):
    command = [
        "podman", "exec", "-i", CONTAINER,
        "psql", "-U", ADMIN_USER,
        "-d", database,
        "-X", "-v", "ON_ERROR_STOP=1",
    ]

    if tuples_only:
        command.extend(["-t", "-A"])

    result = subprocess.run(
        command,
        input=sql,
        text=True,
        capture_output=True,
        timeout=120,
    )

    if result.returncode != 0:
        pytest.fail(
            f"PostgreSQL command failed for {database}.\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )

    return result.stdout.strip()


def get_counts(database):
    output = run_psql(database, COUNT_QUERY, tuples_only=True)
    return json.loads(output)


@pytest.mark.integration
def test_live_finance_fixture_reproducibility():
    if os.environ.get("NORTHSTAR_ENV") != "test":
        pytest.skip("Requires NORTHSTAR_ENV=test.")

    if os.environ.get("NORTHSTAR_RUN_FIXTURE_REPRODUCIBILITY") != "1":
        pytest.skip("Disposable database tests are opt-in.")

    assert FIXTURE_PATH.is_file(), "Finance fixture is missing."

    fixture = FIXTURE_PATH.read_text()

    assert fixture.count("'northstar_finance_test'") == 1
    assert fixture.rstrip().endswith("COMMIT;")

    database = f"northstar_fixture_test_{uuid.uuid4().hex[:12]}"
    created = False

    try:
        run_psql(
            "postgres",
            f"CREATE DATABASE {database} TEMPLATE template0;",
        )
        created = True

        migrations = sorted(
            (PROJECT_ROOT / "db/migrations").glob("00[1-8]_*.sql")
        )

        assert len(migrations) == 8, "Expected migrations 001–008."

        for migration in migrations:
            run_psql(database, migration.read_text())

        adapted_fixture = fixture.replace(
            "'northstar_finance_test'",
            f"'{database}'",
            1,
        )

        # Verify that fixture execution can be rolled back.
        rollback_fixture = (
            adapted_fixture.rstrip()[:-len("COMMIT;")] + "ROLLBACK;\n"
        )

        run_psql(database, rollback_fixture)

        assert get_counts(database) == {
            table: 0 for table in EXPECTED_COUNTS
        }

        # Commit the fixture and verify its expected records.
        run_psql(database, adapted_fixture)

        committed_counts = get_counts(database)
        assert committed_counts == EXPECTED_COUNTS

        # Rerun the fixture and ensure no duplicates are inserted.
        run_psql(database, adapted_fixture)

        assert get_counts(database) == EXPECTED_COUNTS

    finally:
        if created:
            run_psql(
                "postgres",
                f"DROP DATABASE IF EXISTS {database} WITH (FORCE);",
            )
