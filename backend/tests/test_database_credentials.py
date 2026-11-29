import os
import unittest
from unittest.mock import patch

from backend.app.database import get_connection


class TestDatabaseCredentials(unittest.TestCase):

    def setUp(self):
        self.config = {
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "5433",
            "DB_NAME": "northstar_finance",
            "DB_USER": "northstar_admin",
            "DB_PASSWORD": "mock_admin_password",
        }

    @patch("backend.app.database.psycopg.connect")
    @patch("backend.app.database.load_db_config")
    def test_missing_override_password_is_rejected(self, mock_config, mock_connect):
        mock_config.return_value = self.config

        with patch.dict(
            os.environ,
            {"DB_USER": "northstar_api_login"},
        ):
            with patch.dict(os.environ, {"DB_PASSWORD": ""}):
                with self.assertRaisesRegex(ValueError, "DB_PASSWORD"):
                    get_connection()

        mock_connect.assert_not_called()

    @patch("backend.app.database.psycopg.connect")
    @patch("backend.app.database.load_db_config")
    def test_explicit_credentials_are_used(self, mock_config, mock_connect):
        mock_config.return_value = self.config

        with patch.dict(
            os.environ,
            {
                "DB_USER": "northstar_api_login",
                "DB_PASSWORD": "mock_api_password",
                "DB_NAME": "northstar_finance_test",
            },
        ):
            get_connection()

        kwargs = mock_connect.call_args.kwargs
        self.assertEqual(kwargs["user"], "northstar_api_login")
        self.assertEqual(kwargs["password"], "mock_api_password")
        self.assertEqual(kwargs["dbname"], "northstar_finance_test")

    @patch("backend.app.database.psycopg.connect")
    @patch("backend.app.database.load_db_config")
    def test_default_configuration_still_works(self, mock_config, mock_connect):
        mock_config.return_value = self.config

        with patch.dict(os.environ, {}, clear=True):
            get_connection()

        kwargs = mock_connect.call_args.kwargs
        self.assertEqual(kwargs["user"], "northstar_admin")
        self.assertEqual(kwargs["password"], "mock_admin_password")
        self.assertEqual(kwargs["dbname"], "northstar_finance")


    @patch("backend.app.database.psycopg.connect")
    @patch("backend.app.database.load_db_config")
    def test_test_environment_uses_explicit_host_and_port(
        self, mock_config, mock_connect
    ):
        mock_config.return_value = self.config

        with patch.dict(
            os.environ,
            {
                "NORTHSTAR_ENV": "test",
                "DB_HOST": "127.0.0.1",
                "DB_PORT": "5434",
                "DB_NAME": "northstar_finance_test",
                "DB_USER": "northstar_api_login",
                "DB_PASSWORD": "mock_api_password",
            },
            clear=True,
        ):
            get_connection()

        kwargs = mock_connect.call_args.kwargs
        self.assertEqual(kwargs["host"], "127.0.0.1")
        self.assertEqual(kwargs["port"], "5434")
        self.assertEqual(kwargs["dbname"], "northstar_finance_test")
        self.assertEqual(kwargs["user"], "northstar_api_login")


if __name__ == "__main__":
    unittest.main()
