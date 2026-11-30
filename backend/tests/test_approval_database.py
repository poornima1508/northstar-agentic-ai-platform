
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
        with patch.dict(os.environ, {
            "APPROVAL_DB_USER": "northstar_admin",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()

                connect.assert_not_called()

    def test_general_api_credentials_rejected(self):
        with patch.dict(os.environ, {
            "APPROVAL_DB_USER": "northstar_api_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()

                connect.assert_not_called()

    def test_nonproduction_database_restriction(self):
        with patch.dict(os.environ, {
            "APPROVAL_DB_USER": "northstar_approval_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()

                connect.assert_not_called()

    def test_dedicated_login_assumes_executor_role(self):
        with patch.dict(os.environ, {
            "APPROVAL_DB_USER": "northstar_approval_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                get_approval_connection()

                connect.assert_called_once()

                connect.return_value.cursor.return_value.__enter__.return_value.execute.assert_called_once_with(
                    "SET LOCAL ROLE northstar_approval_executor"
                )

    def test_role_activation_failure_rolls_back_and_closes(self):
        with patch.dict(os.environ, {
            "APPROVAL_DB_USER": "northstar_approval_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                connection = connect.return_value

                cursor = (
                    connection.cursor.return_value
                    .__enter__.return_value
                )

                cursor.execute.side_effect = RuntimeError(
                    "Role activation failed"
                )

                with self.assertRaisesRegex(
                    RuntimeError, "Role activation failed"
                ):
                    get_approval_connection()

                connection.rollback.assert_called_once()
                connection.close.assert_called_once()

    def test_production_database_accepted(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "DB_HOST": "northstar-postgres",
            "DB_PORT": "5432",
            "APPROVAL_DB_USER": "northstar_approval_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance",
        }, clear=True):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                get_approval_connection()

                connect.assert_called_once()

                settings = connect.call_args.kwargs

                self.assertEqual(
                    settings["dbname"],
                    "northstar_finance",
                )

                self.assertEqual(
                    settings["host"],
                    "northstar-postgres",
                )

                self.assertEqual(
                    str(settings["port"]),
                    "5432",
                )

                self.assertEqual(
                    settings["user"],
                    "northstar_approval_login",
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

    def test_isolated_test_login_activates_test_executor(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "test",
            "APPROVAL_DB_USER": "northstar_approval_test_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance_test",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                get_approval_connection()

                self.assertEqual(
                    connect.call_args.kwargs["user"],
                    "northstar_approval_test_login",
                )

                self.assertEqual(
                    connect.call_args.kwargs["dbname"],
                    "northstar_finance_test",
                )

                cursor = (
                    connect.return_value.cursor.return_value
                    .__enter__.return_value
                )

                cursor.execute.assert_called_once_with(
                    "SET LOCAL ROLE northstar_approval_test_executor"
                )

    def test_isolated_environment_uses_database_host_and_port_overrides(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "test",
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "5434",
            "APPROVAL_DB_USER": "northstar_approval_test_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance_test",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                get_approval_connection()

                connect.assert_called_once()

                self.assertEqual(
                    connect.call_args.kwargs["host"],
                    "127.0.0.1",
                )

                self.assertEqual(
                    str(connect.call_args.kwargs["port"]),
                    "5434",
                )

                self.assertEqual(
                    connect.call_args.kwargs["dbname"],
                    "northstar_finance_test",
                )

    def test_production_rejects_isolated_test_login(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "APPROVAL_DB_USER": "northstar_approval_test_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()

                connect.assert_not_called()

    def test_test_environment_rejects_production_database(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "test",
            "APPROVAL_DB_USER": "northstar_approval_test_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()

                connect.assert_not_called()

    def test_development_rejects_isolated_test_login(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "development",
            "APPROVAL_DB_USER": "northstar_approval_test_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance_test",
        }):
            with patch(
                "backend.app.approval_database.psycopg.connect"
            ) as connect:
                with self.assertRaises(ValueError):
                    get_approval_connection()

                connect.assert_not_called()

    def test_production_uses_explicit_container_host_and_port(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "DB_HOST": "northstar-postgres",
            "DB_PORT": "5432",
            "APPROVAL_DB_USER": "northstar_approval_login",
            "APPROVAL_DB_PASSWORD": "test-placeholder",
            "APPROVAL_DB_NAME": "northstar_finance",
        }, clear=True):

            with patch(
                "backend.app.approval_database.load_db_config"
            ) as mock_config:

                with patch(
                    "backend.app.approval_database.psycopg.connect"
                ) as connect:

                    get_approval_connection()

                    settings = connect.call_args.kwargs

                    self.assertEqual(
                        settings["host"],
                        "northstar-postgres",
                    )

                    self.assertEqual(
                        str(settings["port"]),
                        "5432",
                    )

                    self.assertEqual(
                        settings["user"],
                        "northstar_approval_login",
                    )

                    self.assertEqual(
                        settings["dbname"],
                        "northstar_finance",
                    )

                    mock_config.assert_not_called()


if __name__ == "__main__":
    unittest.main()
