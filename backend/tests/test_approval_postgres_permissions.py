"""Integration tests for PostgreSQL approval permissions."""

import os
import unittest

from backend.app.database import get_connection
from backend.app.approval_database import get_approval_connection


class TestApprovalPostgresPermissions(unittest.TestCase):

    def require_test_environment(self):
        if os.environ.get("NORTHSTAR_ENV") != "test":
            self.skipTest("Requires NORTHSTAR_ENV=test")

        if os.environ.get("DB_NAME") != "northstar_finance_test":
            self.skipTest("Requires test database")

    def test_restricted_api_cannot_modify_approval_decisions(self):
        self.require_test_environment()

        if os.environ.get("DB_USER") != "northstar_api_login":
            self.skipTest("Requires restricted API database credentials")

        if not os.environ.get("DB_PASSWORD"):
            self.skipTest("Requires restricted API database password")

        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        has_table_privilege(
                            current_user,
                            'public.invoice_approval_requests',
                            'UPDATE'
                        ),
                        has_table_privilege(
                            current_user,
                            'public.invoice_approval_requests',
                            'DELETE'
                        )
                """)
                can_update, can_delete = cursor.fetchone()

        self.assertFalse(can_update)
        self.assertFalse(can_delete)

    def test_approval_executor_has_only_required_permissions(self):
        self.require_test_environment()

        if os.environ.get("APPROVAL_DB_NAME") != "northstar_finance_test":
            self.skipTest("Requires approval test database")

        if os.environ.get("APPROVAL_DB_USER") != "northstar_approval_test_login":
            self.skipTest("Requires isolated approval test login")

        if not os.environ.get("APPROVAL_DB_PASSWORD"):
            self.skipTest("Requires approval executor password")

        with get_approval_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        current_database(),
                        session_user,
                        current_user,
                        has_table_privilege(
                            current_user,
                            'public.supplier_invoices', 'SELECT'
                        ),
                        has_column_privilege(
                            current_user,
                            'public.supplier_invoices',
                            'invoice_id', 'SELECT'
                        ),
                        has_column_privilege(
                            current_user,
                            'public.supplier_invoices',
                            'total_amount', 'SELECT'
                        ),
                        has_column_privilege(
                            current_user,
                            'public.supplier_invoices',
                            'currency_code', 'SELECT'
                        ),
                        has_table_privilege(
                            current_user,
                            'public.supplier_invoices', 'UPDATE'
                        ),
                        has_table_privilege(
                            current_user,
                            'public.supplier_invoices', 'DELETE'
                        ),
                        has_table_privilege(
                            current_user,
                            'public.invoice_approval_requests', 'SELECT'
                        ),
                        has_table_privilege(
                            current_user,
                            'public.invoice_approval_requests', 'UPDATE'
                        ),
                        has_column_privilege(
                            current_user,
                            'public.invoice_approval_requests',
                            'status', 'UPDATE'
                        ),
                        has_column_privilege(
                            current_user,
                            'public.invoice_approval_requests',
                            'decided_by', 'UPDATE'
                        ),
                        has_column_privilege(
                            current_user,
                            'public.invoice_approval_requests',
                            'decision_reason', 'UPDATE'
                        ),
                        has_column_privilege(
                            current_user,
                            'public.invoice_approval_requests',
                            'decided_at', 'UPDATE'
                        ),
                        has_column_privilege(
                            current_user,
                            'public.invoice_approval_requests',
                            'requested_by', 'UPDATE'
                        ),
                        has_table_privilege(
                            current_user,
                            'public.invoice_audit_events', 'INSERT'
                        ),
                        has_sequence_privilege(
                            current_user,
                            'public.invoice_audit_events_event_id_seq',
                            'USAGE'
                        )
                """)
                result = cursor.fetchone()

        (
            database, login_role, effective_role,
            full_select, invoice_id, amount, currency,
            invoice_update, invoice_delete,
            approval_read, approval_update,
            status_update, decided_by_update,
            reason_update, decided_at_update,
            requester_update, audit_insert, sequence_usage,
        ) = result

        self.assertEqual(database, "northstar_finance_test")
        self.assertEqual(login_role, "northstar_approval_test_login")
        self.assertEqual(effective_role, "northstar_approval_test_executor")

        self.assertFalse(full_select)
        self.assertTrue(invoice_id)
        self.assertTrue(amount)
        self.assertTrue(currency)

        self.assertFalse(invoice_update)
        self.assertFalse(invoice_delete)

        self.assertTrue(approval_read)
        self.assertFalse(approval_update)

        self.assertTrue(status_update)
        self.assertTrue(decided_by_update)
        self.assertTrue(reason_update)
        self.assertTrue(decided_at_update)
        self.assertFalse(requester_update)

        self.assertTrue(audit_insert)
        self.assertTrue(sequence_usage)


if __name__ == "__main__":
    unittest.main()
