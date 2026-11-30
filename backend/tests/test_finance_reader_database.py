
"""Security tests for the dedicated Finance Reader connection."""

import os
import unittest

from unittest.mock import call, patch

from backend.app.finance_reader_database import get_finance_reader_connection


class FinanceReaderDatabaseTests(unittest.TestCase):

    def setUp(self):
        environment = patch.dict(
            os.environ,
            {
                "NORTHSTAR_ENV": "development",
                "FINANCE_READER_DB_NAME": "northstar_finance_test",
            },
            clear=True,
        )

        environment.start()
        self.addCleanup(environment.stop)

    def set_reader_credentials(self):
        os.environ["FINANCE_READER_DB_USER"] = (
            "northstar_finance_reader_login"
        )

        os.environ["FINANCE_READER_DB_PASSWORD"] = "test-placeholder"

    def test_unsupported_environment_rejected(self):
        os.environ["NORTHSTAR_ENV"] = "staging"

        with patch(
            "backend.app.finance_reader_database.load_db_config"
        ) as load_config, patch(
            "backend.app.finance_reader_database.psycopg.connect"
        ) as connect:

            with self.assertRaisesRegex(
                ValueError, "Unsupported NORTHSTAR_ENV"
            ):
                get_finance_reader_connection()

            load_config.assert_not_called()
            connect.assert_not_called()

    def test_missing_credentials_rejected(self):
        with patch(
            "backend.app.finance_reader_database.load_db_config",
            return_value={
                "DB_HOST": "localhost",
                "DB_PORT": "5433",
            },
        ), patch(
            "backend.app.finance_reader_database.psycopg.connect"
        ) as connect:

            with self.assertRaises(ValueError):
                get_finance_reader_connection()

            connect.assert_not_called()

    def test_development_loads_local_credentials(self):
        with patch(
            "backend.app.finance_reader_database.load_db_config",
            return_value={
                "DB_HOST": "localhost",
                "DB_PORT": "5433",
                "FINANCE_READER_DB_USER": (
                    "northstar_finance_reader_login"
                ),
                "FINANCE_READER_DB_PASSWORD": "test-placeholder",
                "FINANCE_READER_DB_NAME": "northstar_finance_test",
            },
        ), patch(
            "backend.app.finance_reader_database.psycopg.connect"
        ) as connect:

            get_finance_reader_connection()

            self.assertEqual(
                connect.call_args.kwargs["user"],
                "northstar_finance_reader_login",
            )

            self.assertEqual(
                connect.call_args.kwargs["dbname"],
                "northstar_finance_test",
            )

    def test_production_does_not_use_local_credentials(self):
        os.environ["NORTHSTAR_ENV"] = "production"

        os.environ.pop("FINANCE_READER_DB_NAME", None)

        with patch(
            "backend.app.finance_reader_database.load_db_config",
            return_value={
                "DB_HOST": "localhost",
                "DB_PORT": "5433",
                "FINANCE_READER_DB_USER": (
                    "northstar_finance_reader_login"
                ),
                "FINANCE_READER_DB_PASSWORD": "test-placeholder",
                "FINANCE_READER_DB_NAME": "northstar_finance",
            },
        ) as load_config, patch(
            "backend.app.finance_reader_database.psycopg.connect"
        ) as connect:

            with self.assertRaises(ValueError):
                get_finance_reader_connection()

            load_config.assert_not_called()
            connect.assert_not_called()

    def test_administrator_credentials_rejected(self):
        self.set_reader_credentials()

        os.environ["FINANCE_READER_DB_USER"] = "northstar_admin"

        with patch(
            "backend.app.finance_reader_database.psycopg.connect"
        ) as connect:

            with self.assertRaises(ValueError):
                get_finance_reader_connection()

            connect.assert_not_called()

    def test_development_rejects_production_database(self):
        self.set_reader_credentials()

        os.environ["FINANCE_READER_DB_NAME"] = "northstar_finance"

        with patch(
            "backend.app.finance_reader_database.psycopg.connect"
        ) as connect:

            with self.assertRaises(ValueError):
                get_finance_reader_connection()

            connect.assert_not_called()

    def test_production_rejects_test_database(self):
        self.set_reader_credentials()

        os.environ["NORTHSTAR_ENV"] = "production"

        with patch(
            "backend.app.finance_reader_database.psycopg.connect"
        ) as connect:

            with self.assertRaises(ValueError):
                get_finance_reader_connection()

            connect.assert_not_called()

    def test_production_uses_explicit_container_host_and_port(self):
        with patch.dict(os.environ, {
            "NORTHSTAR_ENV": "production",
            "DB_HOST": "northstar-postgres",
            "DB_PORT": "5432",
            "FINANCE_READER_DB_USER": (
                "northstar_finance_reader_login"
            ),
            "FINANCE_READER_DB_PASSWORD": "test-placeholder",
            "FINANCE_READER_DB_NAME": "northstar_finance",
        }, clear=True):

            with patch(
                "backend.app.finance_reader_database.load_db_config"
            ) as mock_config:

                with patch(
                    "backend.app.finance_reader_database.psycopg.connect"
                ) as connect:

                    get_finance_reader_connection()

                    connect.assert_called_once()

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
                        settings["dbname"],
                        "northstar_finance",
                    )

                    self.assertEqual(
                        settings["user"],
                        "northstar_finance_reader_login",
                    )

                    mock_config.assert_not_called()

    def test_read_only_transaction_and_role_activation(self):
        self.set_reader_credentials()

        with patch(
            "backend.app.finance_reader_database.psycopg.connect"
        ) as connect:

            connection = get_finance_reader_connection()

            cursor = (
                connect.return_value.cursor.return_value
                .__enter__.return_value
            )

            self.assertEqual(
                cursor.execute.call_args_list,
                [
                    call("SET TRANSACTION READ ONLY"),
                    call("SET LOCAL ROLE northstar_finance_reader"),
                ],
            )

            self.assertIs(connection, connect.return_value)

            self.assertEqual(
                connect.call_args.kwargs["dbname"],
                "northstar_finance_test",
            )

    def test_role_activation_failure_closes_connection(self):
        self.set_reader_credentials()

        with patch(
            "backend.app.finance_reader_database.psycopg.connect"
        ) as connect:

            connection = connect.return_value

            cursor = (
                connection.cursor.return_value
                .__enter__.return_value
            )

            cursor.execute.side_effect = [
                None,
                RuntimeError("Role activation failed"),
            ]

            with self.assertRaisesRegex(
                RuntimeError, "Role activation failed"
            ):
                get_finance_reader_connection()

            connection.rollback.assert_called_once()
            connection.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
