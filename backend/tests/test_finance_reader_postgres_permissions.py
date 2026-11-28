"""Opt-in PostgreSQL privilege checks for the Finance Reader role."""

import os

import pytest

from backend.app.finance_reader_database import get_finance_reader_connection


@pytest.mark.skipif(
    os.environ.get("NORTHSTAR_RUN_FINANCE_PERMISSION_TESTS") != "1",
    reason="Finance Reader PostgreSQL permission tests are opt-in.",
)
def test_finance_reader_least_privilege():
    if os.environ.get("NORTHSTAR_ENV") not in {"development", "test"}:
        pytest.fail("Finance Reader permission test requires development or test.")

    if os.environ.get("FINANCE_READER_DB_NAME") != "northstar_finance_test":
        pytest.skip("Explicit Finance Reader test database required.")

    if os.environ.get("FINANCE_READER_DB_USER") != "northstar_finance_reader_login":
        pytest.skip("Dedicated Finance Reader login required.")

    if not os.environ.get("FINANCE_READER_DB_PASSWORD"):
        pytest.skip("Finance Reader password required.")

    from contextlib import closing

    approved_columns = {
        "supplier_invoices": [
            "invoice_id", "status",
        ],
        "supplier_invoice_lines": [
            "invoice_line_id", "invoice_id", "po_id",
            "po_line_id", "line_number",
            "quantity_invoiced", "unit_price",
        ],
        "purchase_order_lines": [
            "po_id", "po_line_id", "item_description",
            "quantity_ordered", "unit_price",
        ],
        "goods_receipts": [
            "receipt_id", "po_id", "status",
        ],
        "goods_receipt_lines": [
            "receipt_id", "po_id", "po_line_id",
            "quantity_received",
        ],
    }

    restricted_columns = {
        "supplier_invoices": [
            "supplier_id", "total_amount", "currency_code",
        ],
        "supplier_invoice_lines": [
            "line_total", "created_at",
        ],
        "purchase_order_lines": [
            "item_code", "line_total", "created_at",
        ],
        "goods_receipts": [
            "receipt_date", "warehouse_code", "received_by",
        ],
        "goods_receipt_lines": [
            "quantity_rejected", "created_at",
        ],
    }

    with closing(get_finance_reader_connection()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_database(), session_user, current_user"
            )
            database, login, role = cursor.fetchone()

            assert database == "northstar_finance_test"
            assert login == "northstar_finance_reader_login"
            assert role == "northstar_finance_reader"

            approved_count = 0

            for table, columns in approved_columns.items():
                cursor.execute(
                    """
                    SELECT
                        has_table_privilege(current_user, %s, 'SELECT'),
                        has_table_privilege(current_user, %s, 'INSERT'),
                        has_table_privilege(current_user, %s, 'UPDATE'),
                        has_table_privilege(current_user, %s, 'DELETE')
                    """,
                    tuple(f"public.{table}" for _ in range(4)),
                )

                privileges = cursor.fetchone()

                assert privileges == (False, False, False, False), (
                    f"Unexpected table-level privileges on {table}: "
                    f"{privileges}"
                )

                for column in columns:
                    cursor.execute(
                        """
                        SELECT has_column_privilege(
                            current_user, %s, %s, 'SELECT'
                        )
                        """,
                        (f"public.{table}", column),
                    )

                    assert cursor.fetchone()[0], (
                        f"SELECT denied on approved column "
                        f"{table}.{column}"
                    )
                    approved_count += 1

                for column in restricted_columns[table]:
                    cursor.execute(
                        """
                        SELECT has_column_privilege(
                            current_user, %s, %s, 'SELECT'
                        )
                        """,
                        (f"public.{table}", column),
                    )

                    assert not cursor.fetchone()[0], (
                        f"Unauthorized SELECT permitted on "
                        f"{table}.{column}"
                    )

            assert approved_count == 21, (
                f"Expected 21 approved columns, found {approved_count}"
            )

            # Check every actual column, including newly added columns.
            for table, allowed in approved_columns.items():
                cursor.execute(
                    """
                    SELECT a.attname
                    FROM pg_catalog.pg_attribute AS a
                    JOIN pg_catalog.pg_class AS c
                      ON c.oid = a.attrelid
                    JOIN pg_catalog.pg_namespace AS n
                      ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public'
                      AND c.relname = %s
                      AND c.relkind IN ('r', 'p')
                      AND a.attnum > 0
                      AND NOT a.attisdropped
                    ORDER BY a.attnum
                    """,
                    (table,),
                )
                actual_columns = [row[0] for row in cursor.fetchall()]
                assert actual_columns, f"No columns found for {table}"
                assert set(allowed).issubset(actual_columns), (
                    f"Approved column missing from {table}"
                )

                for column in actual_columns:
                    cursor.execute(
                        """
                        SELECT has_column_privilege(
                            current_user, %s, %s, 'SELECT'
                        )
                        """,
                        (f"public.{table}", column),
                    )
                    actual_access = cursor.fetchone()[0]
                    expected_access = column in allowed
                    assert actual_access == expected_access, (
                        f"Unexpected SELECT access for {table}.{column}: "
                        f"expected={expected_access}, actual={actual_access}"
                    )

            for table in (
                "invoice_approval_requests",
                "invoice_audit_events",
            ):
                cursor.execute(
                    """
                    SELECT has_table_privilege(current_user, %s, 'SELECT')
                    """,
                    (f"public.{table}",),
                )
                assert not cursor.fetchone()[0], (
                    f"Unauthorized SELECT permitted on {table}"
                )


@pytest.mark.skipif(
    os.environ.get("NORTHSTAR_RUN_FINANCE_PERMISSION_TESTS") != "1",
    reason="Finance Reader PostgreSQL permission tests are opt-in.",
)
def test_finance_reader_role_and_transaction_isolation():
    """Verify role isolation and actual PostgreSQL write rejection."""
    from contextlib import closing

    import psycopg

    if os.environ.get("NORTHSTAR_ENV") != "test":
        pytest.fail("Live security test requires NORTHSTAR_ENV=test.")

    if os.environ.get("FINANCE_READER_DB_NAME") != "northstar_finance_test":
        pytest.skip("Explicit Finance Reader test database required.")

    if os.environ.get("FINANCE_READER_DB_USER") != "northstar_finance_reader_login":
        pytest.skip("Dedicated Finance Reader login required.")

    if not os.environ.get("FINANCE_READER_DB_PASSWORD"):
        pytest.skip("Finance Reader password required.")

    with closing(get_finance_reader_connection()) as connection:
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT current_database(), session_user, current_user,
                           current_setting('transaction_read_only')
                """)
                database, login, role, read_only = cursor.fetchone()

                assert database == "northstar_finance_test"
                assert login == "northstar_finance_reader_login"
                assert role == "northstar_finance_reader"
                assert read_only == "on"

                cursor.execute("""
                    SELECT r.rolname
                    FROM pg_catalog.pg_roles r
                    WHERE pg_has_role(
                        'northstar_finance_reader_login',
                        r.oid,
                        'SET'
                    )
                    AND r.rolname <> 'northstar_finance_reader_login'
                    ORDER BY r.rolname
                """)

                roles = [row[0] for row in cursor.fetchall()]
                assert roles == ["northstar_finance_reader"]

                cursor.execute("""
                    SELECT
                        has_table_privilege(
                            'northstar_finance_reader_login',
                            'public.supplier_invoices',
                            'SELECT'
                        ),
                        has_table_privilege(
                            'northstar_finance_reader_login',
                            'public.supplier_invoices',
                            'UPDATE'
                        ),
                        has_table_privilege(
                            'northstar_finance_reader_login',
                            'public.invoice_approval_requests',
                            'SELECT'
                        )
                """)

                direct_read, direct_update, approval_read = cursor.fetchone()
                assert not direct_read
                assert not direct_update
                assert not approval_read

                with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
                    cursor.execute(
                        "CREATE TEMP TABLE northstar_reader_write_test (id integer)"
                    )
        finally:
            connection.rollback()
