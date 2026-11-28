"""Live PostgreSQL isolation checks for the approval test executor."""

import os

import pytest

from backend.app.approval_database import get_approval_connection


def test_approval_test_executor_role_isolation():
    if os.environ.get("NORTHSTAR_ENV") != "test":
        pytest.skip("Requires NORTHSTAR_ENV=test.")

    if os.environ.get("DB_NAME") != "northstar_finance_test":
        pytest.skip("Requires the test database.")

    if os.environ.get("APPROVAL_DB_NAME") != "northstar_finance_test":
        pytest.skip("Requires the isolated approval database.")

    if os.environ.get("APPROVAL_DB_USER") != "northstar_approval_test_login":
        pytest.skip("Requires the isolated approval login.")

    if not os.environ.get("APPROVAL_DB_PASSWORD"):
        pytest.skip("Requires approval test credentials.")

    with get_approval_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT current_database(), session_user, current_user
            """)
            assert cursor.fetchone() == (
                "northstar_finance_test",
                "northstar_approval_test_login",
                "northstar_approval_test_executor",
            )

            cursor.execute("""
                SELECT
                    m.inherit_option,
                    m.set_option,
                    m.admin_option
                FROM pg_catalog.pg_auth_members AS m
                JOIN pg_catalog.pg_roles AS member
                  ON member.oid = m.member
                JOIN pg_catalog.pg_roles AS granted
                  ON granted.oid = m.roleid
                WHERE member.rolname = 'northstar_approval_test_login'
                  AND granted.rolname = 'northstar_approval_test_executor'
            """)
            assert cursor.fetchall() == [(False, True, False)]

            cursor.execute("""
                SELECT rolname, rolcanlogin, rolinherit,
                       rolsuper, rolcreatedb, rolcreaterole,
                       rolreplication, rolbypassrls
                FROM pg_catalog.pg_roles
                WHERE rolname IN (
                    'northstar_approval_test_login',
                    'northstar_approval_test_executor'
                )
            """)
            roles = {
                row[0]: row[1:]
                for row in cursor.fetchall()
            }

            assert roles == {
                "northstar_approval_test_login": (
                    True, False, False, False,
                    False, False, False,
                ),
                "northstar_approval_test_executor": (
                    False, False, False, False,
                    False, False, False,
                ),
            }

            cursor.execute("""
                SELECT
                    has_table_privilege(
                        current_user,
                        'public.supplier_invoices',
                        'UPDATE'
                    ),
                    has_table_privilege(
                        current_user,
                        'public.supplier_invoices',
                        'DELETE'
                    ),
                    pg_has_role(
                        session_user,
                        'northstar_finance_reader',
                        'MEMBER'
                    )
            """)
            can_update, can_delete, finance_reader_member = cursor.fetchone()

            assert can_update is False
            assert can_delete is False
            assert finance_reader_member is False

            cursor.execute("""
                SELECT
                    has_table_privilege(
                        current_user, 'public.supplier_invoices', 'SELECT'
                    ),
                    has_column_privilege(
                        current_user, 'public.supplier_invoices',
                        'invoice_id', 'SELECT'
                    ),
                    has_column_privilege(
                        current_user, 'public.supplier_invoices',
                        'total_amount', 'SELECT'
                    ),
                    has_column_privilege(
                        current_user, 'public.supplier_invoices',
                        'currency_code', 'SELECT'
                    ),
                    has_table_privilege(
                        current_user, 'public.invoice_approval_requests',
                        'SELECT'
                    ),
                    has_table_privilege(
                        current_user, 'public.invoice_approval_requests',
                        'UPDATE'
                    ),
                    has_table_privilege(
                        current_user, 'public.invoice_approval_requests',
                        'DELETE'
                    ),
                    has_column_privilege(
                        current_user, 'public.invoice_approval_requests',
                        'status', 'UPDATE'
                    ),
                    has_column_privilege(
                        current_user, 'public.invoice_approval_requests',
                        'decided_by', 'UPDATE'
                    ),
                    has_column_privilege(
                        current_user, 'public.invoice_approval_requests',
                        'decision_reason', 'UPDATE'
                    ),
                    has_column_privilege(
                        current_user, 'public.invoice_approval_requests',
                        'decided_at', 'UPDATE'
                    ),
                    has_column_privilege(
                        current_user, 'public.invoice_approval_requests',
                        'requested_by', 'UPDATE'
                    ),
                    has_table_privilege(
                        current_user, 'public.invoice_audit_events', 'INSERT'
                    ),
                    has_sequence_privilege(
                        current_user,
                        'public.invoice_audit_events_event_id_seq',
                        'USAGE'
                    )
            """)

            assert cursor.fetchone() == (
                False, True, True, True,
                True, False, False,
                True, True, True, True,
                False, True, True,
            )
