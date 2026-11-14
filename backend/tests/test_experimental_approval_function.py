"""Ensure the experimental approval function is not deployed."""

import os
import unittest

from backend.app.database import get_connection


class ExperimentalApprovalFunctionTests(unittest.TestCase):

    def test_experimental_function_not_installed(self):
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
                    SELECT to_regprocedure(
                        'public.record_approval_decision(bigint,text,text,text)'
                    )
                    """
                )
                function = cursor.fetchone()[0]

        self.assertIsNone(
            function,
            "Experimental approval function must not be installed",
        )


if __name__ == "__main__":
    unittest.main()
