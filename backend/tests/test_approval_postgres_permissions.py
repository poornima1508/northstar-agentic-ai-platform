"""Integration tests for PostgreSQL approval permissions."""

import os
import unittest

from backend.app.database import get_connection


class TestApprovalPostgresPermissions(unittest.TestCase):

    def test_restricted_api_cannot_modify_approval_decisions(self):
        if os.environ.get("DB_NAME") != "northstar_finance_test":
            self.skipTest("Requires explicit test database configuration")

        if os.environ.get("DB_USER") != "northstar_api_login":
            self.skipTest("Requires restricted API database credentials")

        if not os.environ.get("DB_PASSWORD"):
            self.skipTest("Requires restricted API database password")

        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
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
                    """
                )
                can_update, can_delete = cursor.fetchone()

        self.assertFalse(can_update)
        self.assertFalse(can_delete)


if __name__ == "__main__":
    unittest.main()
