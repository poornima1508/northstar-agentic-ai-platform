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

    approved_tables = (
        "supplier_invoices",
        "supplier_invoice_lines",
        "purchase_order_lines",
        "goods_receipts",
        "goods_receipt_lines",
    )

    with closing(get_finance_reader_connection()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_database(), session_user, current_user"
            )
            database, login, role = cursor.fetchone()

            assert database == "northstar_finance_test"
            assert login == "northstar_finance_reader_login"
            assert role == "northstar_finance_reader"

            for table in approved_tables:
                cursor.execute(
                    """
                    SELECT
                        has_table_privilege(current_user, %s, 'SELECT'),
                        has_table_privilege(current_user, %s, 'INSERT'),
                        has_table_privilege(current_user, %s, 'UPDATE'),
                        has_table_privilege(current_user, %s, 'DELETE')
                    """,
                    (
                        f"public.{table}",
                        f"public.{table}",
                        f"public.{table}",
                        f"public.{table}",
                    ),
                )
                can_read, can_insert, can_update, can_delete = cursor.fetchone()

                assert can_read, f"SELECT denied on {table}"
                assert not can_insert, f"INSERT permitted on {table}"
                assert not can_update, f"UPDATE permitted on {table}"
                assert not can_delete, f"DELETE permitted on {table}"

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
