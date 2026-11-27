"""Credential resolution tests for the Finance MCP client."""

import os
import unittest

from unittest.mock import patch

from backend.app.services.finance_mcp_client import (
    resolve_finance_reader_credentials,
)


class FinanceMCPClientCredentialTests(unittest.TestCase):

    def setUp(self):
        self.local_config = {
            "DB_HOST": "localhost",
            "DB_PORT": "5433",
            "FINANCE_READER_DB_USER": "northstar_finance_reader_login",
            "FINANCE_READER_DB_PASSWORD": "test-placeholder-not-real",
            "FINANCE_READER_DB_NAME": "northstar_finance_test",
        }

    def test_development_uses_local_config(self):
        with patch.dict(
            os.environ,
            {"NORTHSTAR_ENV": "development"},
            clear=True,
        ):
            with patch(
                "backend.app.services.finance_mcp_client.load_db_config",
                return_value=self.local_config,
            ):
                result = resolve_finance_reader_credentials()

        self.assertEqual(result["NORTHSTAR_ENV"], "development")
        self.assertEqual(result["DB_HOST"], "localhost")
        self.assertEqual(result["DB_PORT"], "5433")
        self.assertEqual(
            result["FINANCE_READER_DB_USER"],
            "northstar_finance_reader_login",
        )
        self.assertEqual(
            result["FINANCE_READER_DB_NAME"],
            "northstar_finance_test",
        )

    def test_unsupported_environment_is_rejected(self):
        with patch.dict(
            os.environ,
            {"NORTHSTAR_ENV": "staging"},
            clear=True,
        ):
            with patch(
                "backend.app.services.finance_mcp_client.load_db_config",
            ) as load_config:
                with self.assertRaisesRegex(
                    ValueError, "Unsupported NORTHSTAR_ENV"
                ):
                    resolve_finance_reader_credentials()

                load_config.assert_not_called()

    def test_production_requires_explicit_environment_settings(self):
        with patch.dict(
            os.environ,
            {"NORTHSTAR_ENV": "production"},
            clear=True,
        ):
            with patch(
                "backend.app.services.finance_mcp_client.load_db_config",
            ) as load_config:
                with self.assertRaises(ValueError):
                    resolve_finance_reader_credentials()

                load_config.assert_not_called()

    def test_production_uses_only_environment_settings(self):
        production_settings = {
            "NORTHSTAR_ENV": "production",
            "DB_HOST": "production-db",
            "DB_PORT": "5432",
            "FINANCE_READER_DB_USER": "northstar_finance_reader_login",
            "FINANCE_READER_DB_PASSWORD": "production-placeholder",
            "FINANCE_READER_DB_NAME": "northstar_finance",
        }

        with patch.dict(os.environ, production_settings, clear=True):
            with patch(
                "backend.app.services.finance_mcp_client.load_db_config",
            ) as load_config:
                result = resolve_finance_reader_credentials()

        self.assertEqual(result, production_settings)
        load_config.assert_not_called()

    def test_environment_credentials_take_precedence(self):
        environment_settings = {
            "NORTHSTAR_ENV": "development",
            "DB_HOST": "environment-db",
            "DB_PORT": "5434",
            "FINANCE_READER_DB_USER": "northstar_finance_reader_login",
            "FINANCE_READER_DB_PASSWORD": "environment-placeholder",
            "FINANCE_READER_DB_NAME": "northstar_finance_test",
        }

        with patch.dict(os.environ, environment_settings, clear=True):
            with patch(
                "backend.app.services.finance_mcp_client.load_db_config",
                return_value=self.local_config,
            ):
                result = resolve_finance_reader_credentials()

        self.assertEqual(result, environment_settings)


if __name__ == "__main__":
    unittest.main()
