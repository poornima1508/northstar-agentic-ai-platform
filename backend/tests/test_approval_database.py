"""Security tests for the dedicated approval database connection."""

import os
import unittest
from unittest.mock import patch

from backend.app.approval_database import get_approval_connection


class ApprovalDatabaseTests(unittest.TestCase):

    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "NORTHSTAR_ENV": "development",
                "APPROVAL_DB_NAME": "northstar_finance_test",
            },
            clear=True,
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_missing_credentials_rejected(self):
        with patch(
            "backend.app.approval_database.psycopg.connect"
        ) as connect:
            with self.assertRaises(ValueError):
                get_approval_connection()

            connect.assert_not_called()

    def test_administrator_credentials_rejected(self):
        with patch.dict(
            os.environ,
            {
                "APPROVAL_DB_USER": "northstar_admin",
                "APPROVAL_DB_PASSWORD": "test-placeholder",
            },
        ):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()

                connect.assert_not_called()

    def test_general_api_credentials_rejected(self):
        with patch.dict(
            os.environ,
            {
                "APPROVAL_DB_USER": "northstar_api_login",
                "APPROVAL_DB_PASSWORD": "test-placeholder",
            },
        ):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()

                connect.assert_not_called()

    def test_nonproduction_database_restriction(self):
        with patch.dict(
            os.environ,
            {
                "APPROVAL_DB_USER": "northstar_approval_login",
                "APPROVAL_DB_PASSWORD": "test-placeholder",
                "APPROVAL_DB_NAME": "northstar_finance",
            },
        ):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()

                connect.assert_not_called()


    def test_dedicated_login_assumes_executor_role(self):
        with patch.dict(
            os.environ,
            {
                "APPROVAL_DB_USER": "northstar_approval_login",
                "APPROVAL_DB_PASSWORD": "test-placeholder",
            },
        ):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                get_approval_connection()

                connect.assert_called_once()
                connect.return_value.cursor.return_value.__enter__.return_value.execute.assert_called_once_with(
                    "SET LOCAL ROLE northstar_approval_executor"
                )



    def test_production_database_accepted(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "APPROVAL_DB_USER": "northstar_approval_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                get_approval_connection()
                connect.assert_called_once()
                self.assertEqual(
                    connect.call_args.kwargs["dbname"],
                    "northstar_finance",
                )

    def test_production_rejects_test_database(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "APPROVAL_DB_USER": "northstar_approval_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance_test",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()
                connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
