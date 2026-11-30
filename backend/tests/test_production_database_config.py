
"""Regression tests for production database credentials."""

import os
import unittest

from unittest.mock import patch

from backend.app.database import get_connection


class ProductionDatabaseConfigTests(unittest.TestCase):

    def test_missing_credentials_rejected(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "DB_USER": "",
            "DB_PASSWORD": "",
            "DB_NAME": "",
        }, clear=True):

            with patch("backend.app.database.psycopg.connect") as connect:
                with self.assertRaisesRegex(
                    ValueError, "Production requires explicit"
                ):
                    get_connection()

                connect.assert_not_called()

    def test_administrator_credentials_rejected(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "DB_USER": "northstar_admin",
            "DB_PASSWORD": "test-only-placeholder",
            "DB_NAME": "northstar_finance",
        }, clear=True):

            with patch("backend.app.database.psycopg.connect") as connect:
                with self.assertRaisesRegex(
                    ValueError, "Administrator database credentials"
                ):
                    get_connection()

                connect.assert_not_called()

    def test_restricted_credentials_accepted(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "DB_HOST": "northstar-postgres",
            "DB_PORT": "5432",
            "DB_USER": "northstar_api_login",
            "DB_PASSWORD": "test-only-placeholder",
            "DB_NAME": "northstar_finance",
        }, clear=True):

            with patch("backend.app.database.psycopg.connect") as connect:
                get_connection()

                connect.assert_called_once()

                settings = connect.call_args.kwargs

                self.assertEqual(
                    settings["user"], "northstar_api_login"
                )
                self.assertEqual(
                    settings["dbname"], "northstar_finance"
                )
                self.assertEqual(
                    settings["host"], "northstar-postgres"
                )
                self.assertEqual(
                    settings["port"], "5432"
                )

    def test_test_database_rejected_in_production(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "DB_USER": "northstar_api_login",
            "DB_PASSWORD": "test-only-placeholder",
            "DB_NAME": "northstar_finance_test",
        }, clear=True):

            with patch("backend.app.database.psycopg.connect") as connect:
                with self.assertRaisesRegex(
                    ValueError, "approved database northstar_finance"
                ):
                    get_connection()

                connect.assert_not_called()

    def test_unexpected_database_account_rejected(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "DB_USER": "unexpected_database_user",
            "DB_PASSWORD": "test-only-placeholder",
            "DB_NAME": "northstar_finance",
        }, clear=True):

            with patch("backend.app.database.psycopg.connect") as connect:
                with self.assertRaisesRegex(
                    ValueError,
                    "approved restricted API database account"
                ):
                    get_connection()

                connect.assert_not_called()

    def test_production_uses_explicit_container_host_and_port(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "DB_HOST": "northstar-postgres",
            "DB_PORT": "5432",
            "DB_USER": "northstar_api_login",
            "DB_PASSWORD": "test-only-placeholder",
            "DB_NAME": "northstar_finance",
        }, clear=True):

            with patch(
                "backend.app.database.load_db_config"
            ) as mock_config:

                with patch(
                    "backend.app.database.psycopg.connect"
                ) as connect:

                    get_connection()

                    settings = connect.call_args.kwargs

                    self.assertEqual(
                        settings["host"], "northstar-postgres"
                    )
                    self.assertEqual(
                        settings["port"], "5432"
                    )
                    self.assertEqual(
                        settings["user"], "northstar_api_login"
                    )
                    self.assertEqual(
                        settings["dbname"], "northstar_finance"
                    )

                    mock_config.assert_not_called()


if __name__ == "__main__":
    unittest.main()
