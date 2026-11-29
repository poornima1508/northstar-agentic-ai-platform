"""Security tests for Finance MCP response validation."""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.app.services.finance_mcp_client import fetch_invoice_evaluation


class FinanceMCPClientValidationTests(unittest.TestCase):

    @patch(
        "backend.app.services.finance_mcp_client.resolve_finance_reader_credentials"
    )
    @patch("backend.app.services.finance_mcp_client.Client")
    def test_rejects_mismatched_invoice_id(self, mock_client, mock_credentials):
        """An MCP response must belong to the requested invoice."""

        mock_credentials.return_value = {
            "FINANCE_READER_DB_USER": "test_reader",
            "FINANCE_READER_DB_PASSWORD": "test-placeholder",
            "FINANCE_READER_DB_NAME": "test_db",
        }

        response = MagicMock()
        response.is_error = False
        response.structured_content = {
            "evaluation": {
                "invoice_id": "INV-99999",
                "evaluation_status": "MATCHED",
                "line_count": 1,
                "lines": [
                    {
                        "status": "MATCHED",
                        "exceptions": [],
                    }
                ],
            }
        }

        client = AsyncMock()
        client.call_tool.return_value = response
        mock_client.return_value.__aenter__ = AsyncMock(return_value=client)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

        with self.assertRaisesRegex(
            ValueError, "invoice ID mismatch"
        ):
            asyncio.run(fetch_invoice_evaluation("INV-10482"))

        client.call_tool.assert_awaited_once_with(
            "evaluate_finance_invoice",
            {"invoice_id": "INV-10482"},
        )


    @patch(
        "backend.app.services.finance_mcp_client.resolve_finance_reader_credentials"
    )
    @patch("backend.app.services.finance_mcp_client.Client")
    def test_rejects_missing_invoice_id(self, mock_client, mock_credentials):
        """An MCP evaluation without an invoice ID must be rejected."""

        mock_credentials.return_value = {
            "FINANCE_READER_DB_USER": "test_reader",
            "FINANCE_READER_DB_PASSWORD": "test-placeholder",
            "FINANCE_READER_DB_NAME": "test_db",
        }

        response = MagicMock()
        response.is_error = False
        response.structured_content = {
            "evaluation": {
                "evaluation_status": "MATCHED",
                "line_count": 1,
                "lines": [
                    {
                        "status": "MATCHED",
                        "exceptions": [],
                    }
                ],
            }
        }

        client = AsyncMock()
        client.call_tool.return_value = response
        mock_client.return_value.__aenter__ = AsyncMock(return_value=client)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

        with self.assertRaisesRegex(ValueError, "invoice ID mismatch"):
            asyncio.run(fetch_invoice_evaluation("INV-10482"))

        client.call_tool.assert_awaited_once_with(
            "evaluate_finance_invoice",
            {"invoice_id": "INV-10482"},
        )


    @patch(
        "backend.app.services.finance_mcp_client.resolve_finance_reader_credentials"
    )
    @patch("backend.app.services.finance_mcp_client.Client")
    def test_rejects_invalid_evaluation_status(
        self, mock_client, mock_credentials
    ):
        """MCP must not return unsupported financial evaluation statuses."""

        mock_credentials.return_value = {
            "FINANCE_READER_DB_USER": "test_reader",
            "FINANCE_READER_DB_PASSWORD": "test-placeholder",
            "FINANCE_READER_DB_NAME": "test_db",
        }

        response = MagicMock()
        response.is_error = False
        response.structured_content = {
            "evaluation": {
                "invoice_id": "INV-10482",
                "evaluation_status": "AUTHORIZED",
                "line_count": 1,
                "lines": [
                    {
                        "status": "MATCHED",
                        "exceptions": [],
                    }
                ],
            }
        }

        client = AsyncMock()
        client.call_tool.return_value = response
        mock_client.return_value.__aenter__ = AsyncMock(return_value=client)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

        with self.assertRaisesRegex(ValueError, "evaluation status"):
            asyncio.run(fetch_invoice_evaluation("INV-10482"))

        client.call_tool.assert_awaited_once_with(
            "evaluate_finance_invoice",
            {"invoice_id": "INV-10482"},
        )


    @patch(
        "backend.app.services.finance_mcp_client.resolve_finance_reader_credentials"
    )
    @patch("backend.app.services.finance_mcp_client.Client")
    def test_rejects_mismatched_line_count(
        self, mock_client, mock_credentials
    ):
        """MCP line_count must match the actual returned invoice lines."""

        mock_credentials.return_value = {
            "FINANCE_READER_DB_USER": "test_reader",
            "FINANCE_READER_DB_PASSWORD": "test-placeholder",
            "FINANCE_READER_DB_NAME": "test_db",
        }

        response = MagicMock()
        response.is_error = False
        response.structured_content = {
            "evaluation": {
                "invoice_id": "INV-10482",
                "evaluation_status": "MATCHED",
                "line_count": 5,
                "lines": [
                    {"status": "MATCHED", "exceptions": []},
                    {"status": "MATCHED", "exceptions": []},
                ],
            }
        }

        client = AsyncMock()
        client.call_tool.return_value = response
        mock_client.return_value.__aenter__ = AsyncMock(return_value=client)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

        with self.assertRaisesRegex(ValueError, "line count"):
            asyncio.run(fetch_invoice_evaluation("INV-10482"))

        client.call_tool.assert_awaited_once_with(
            "evaluate_finance_invoice",
            {"invoice_id": "INV-10482"},
        )


    @patch(
        "backend.app.services.finance_mcp_client.resolve_finance_reader_credentials"
    )
    @patch("backend.app.services.finance_mcp_client.Client")
    def test_rejects_malformed_invoice_line(
        self, mock_client, mock_credentials
    ):
        """Every MCP invoice line must be a structured dictionary."""

        mock_credentials.return_value = {
            "FINANCE_READER_DB_USER": "test_reader",
            "FINANCE_READER_DB_PASSWORD": "test-placeholder",
            "FINANCE_READER_DB_NAME": "test_db",
        }

        response = MagicMock()
        response.is_error = False
        response.structured_content = {
            "evaluation": {
                "invoice_id": "INV-10482",
                "evaluation_status": "MATCHED",
                "line_count": 1,
                "lines": ["INVALID_LINE"],
            }
        }

        client = AsyncMock()
        client.call_tool.return_value = response
        mock_client.return_value.__aenter__ = AsyncMock(return_value=client)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

        with self.assertRaisesRegex(ValueError, "invoice line"):
            asyncio.run(fetch_invoice_evaluation("INV-10482"))

        client.call_tool.assert_awaited_once_with(
            "evaluate_finance_invoice",
            {"invoice_id": "INV-10482"},
        )


    @patch(
        "backend.app.services.finance_mcp_client.resolve_finance_reader_credentials"
    )
    @patch("backend.app.services.finance_mcp_client.Client")
    def test_rejects_invalid_invoice_line_status(
        self, mock_client, mock_credentials
    ):
        """Invoice lines must use supported matching statuses."""

        mock_credentials.return_value = {
            "FINANCE_READER_DB_USER": "test_reader",
            "FINANCE_READER_DB_PASSWORD": "test-placeholder",
            "FINANCE_READER_DB_NAME": "test_db",
        }

        response = MagicMock()
        response.is_error = False
        response.structured_content = {
            "evaluation": {
                "invoice_id": "INV-10482",
                "evaluation_status": "MATCHED",
                "line_count": 1,
                "lines": [
                    {
                        "status": "AUTHORIZED",
                        "exceptions": [],
                    }
                ],
            }
        }

        client = AsyncMock()
        client.call_tool.return_value = response
        mock_client.return_value.__aenter__ = AsyncMock(return_value=client)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

        with self.assertRaisesRegex(ValueError, "invoice line status"):
            asyncio.run(fetch_invoice_evaluation("INV-10482"))

        client.call_tool.assert_awaited_once_with(
            "evaluate_finance_invoice",
            {"invoice_id": "INV-10482"},
        )


    @patch(
        "backend.app.services.finance_mcp_client.resolve_finance_reader_credentials"
    )
    @patch("backend.app.services.finance_mcp_client.StdioTransport")
    @patch("backend.app.services.finance_mcp_client.Client")
    def test_subprocess_receives_only_approved_settings(
        self, mock_client, mock_transport, mock_credentials
    ):
        """Only approved Finance Reader settings are passed to MCP."""
        credentials = {
            "NORTHSTAR_ENV": "development",
            "DB_HOST": "localhost",
            "DB_PORT": "5433",
            "FINANCE_READER_DB_USER": "northstar_finance_reader_login",
            "FINANCE_READER_DB_PASSWORD": "test-placeholder",
            "FINANCE_READER_DB_NAME": "northstar_finance_test",
        }
        mock_credentials.return_value = credentials

        response = MagicMock()
        response.is_error = False
        response.structured_content = {
            "evaluation": {
                "invoice_id": "INV-10482",
                "evaluation_status": "MATCHED",
                "line_count": 0,
                "lines": [],
            }
        }

        client = AsyncMock()
        client.call_tool.return_value = response
        mock_client.return_value.__aenter__ = AsyncMock(return_value=client)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

        asyncio.run(fetch_invoice_evaluation("INV-10482"))

        mock_transport.assert_called_once()
        passed_environment = mock_transport.call_args.kwargs["env"]

        self.assertEqual(passed_environment, credentials)
        self.assertEqual(
            set(passed_environment),
            {
                "NORTHSTAR_ENV",
                "DB_HOST",
                "DB_PORT",
                "FINANCE_READER_DB_USER",
                "FINANCE_READER_DB_PASSWORD",
                "FINANCE_READER_DB_NAME",
            },
        )
        self.assertNotIn("DB_USER", passed_environment)
        self.assertNotIn("DB_PASSWORD", passed_environment)
        self.assertEqual(mock_client.call_args.args[0], mock_transport.return_value)


    @patch(
        "backend.app.services.finance_mcp_client.resolve_finance_reader_credentials"
    )
    @patch("backend.app.services.finance_mcp_client.Client")
    def test_rejects_invalid_invoice_line_exceptions(
        self, mock_client, mock_credentials
    ):
        """Reject malformed exception data before compliance processing."""

        mock_credentials.return_value = {
            "NORTHSTAR_ENV": "test",
            "DB_HOST": "localhost",
            "DB_PORT": "5433",
            "FINANCE_READER_DB_USER": "northstar_finance_reader_login",
            "FINANCE_READER_DB_PASSWORD": "test-placeholder",
            "FINANCE_READER_DB_NAME": "northstar_finance_test",
        }

        response = MagicMock()
        response.is_error = False
        response.structured_content = {
            "evaluation": {
                "invoice_id": "INV-10482",
                "evaluation_status": "BLOCKED",
                "line_count": 1,
                "lines": [
                    {
                        "status": "BLOCKED",
                        "exceptions": None,
                    }
                ],
            }
        }

        client = AsyncMock()
        client.call_tool.return_value = response
        mock_client.return_value.__aenter__ = AsyncMock(return_value=client)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)

        with self.assertRaisesRegex(ValueError, "invoice line exceptions"):
            asyncio.run(fetch_invoice_evaluation("INV-10482"))

        client.call_tool.assert_awaited_once_with(
            "evaluate_finance_invoice",
            {"invoice_id": "INV-10482"},
        )


if __name__ == "__main__":
    unittest.main()
