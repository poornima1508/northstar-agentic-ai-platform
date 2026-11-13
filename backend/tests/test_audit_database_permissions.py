"""Regression checks for restricted audit database permissions."""

import unittest
from unittest.mock import MagicMock, patch

from backend.app.database import get_connection


class TestAuditDatabasePermissions(unittest.TestCase):

    @patch("backend.app.database.psycopg.connect")
    @patch("backend.app.database.load_db_config")
    @patch.dict(
        "os.environ",
        {
            "DB_USER": "northstar_api_login",
            "DB_PASSWORD": "test-only-password",
            "DB_NAME": "northstar_finance_test",
        },
    )
    def test_restricted_connection_uses_api_credentials(
        self, mock_config, mock_connect
    ):
        mock_config.return_value = {
            "DB_HOST": "localhost",
            "DB_PORT": 5433,
            "DB_NAME": "northstar_finance",
            "DB_USER": "northstar_admin",
            "DB_PASSWORD": "admin-password",
        }
        mock_connect.return_value = MagicMock()

        get_connection()

        kwargs = mock_connect.call_args.kwargs

        self.assertEqual(kwargs["user"], "northstar_api_login")
        self.assertEqual(kwargs["password"], "test-only-password")
        self.assertEqual(kwargs["dbname"], "northstar_finance_test")
        self.assertNotEqual(kwargs["user"], "northstar_admin")


if __name__ == "__main__":
    unittest.main()
