"""Automated tests for the Northstar Finance MCP server."""

import asyncio
import unittest
from unittest.mock import patch

from fastmcp import Client

from backend.app.mcp.finance_mcp_server import mcp


class TestFinanceMCPServer(unittest.TestCase):

    def setUp(self):
        self.evaluation = {
            "tool_name": "get_invoice_evaluation",
            "invoice_id": "INV-10482",
            "evaluation": {
                "invoice_id": "INV-10482",
                "evaluation_status": "BLOCKED",
                "line_count": 2,
                "lines": [
                    {"exceptions": ["PRICE_EXCEPTION"]},
                    {"exceptions": ["RECEIPT_SHORTAGE"]},
                ],
            },
            "read_only": True,
        }

    def test_tool_discovery(self):
        async def run():
            async with Client(mcp) as client:
                tools = await client.list_tools()

                names = [tool.name for tool in tools]

                self.assertIn("evaluate_finance_invoice", names)

                tool = next(
                    tool for tool in tools
                    if tool.name == "evaluate_finance_invoice"
                )

                self.assertIn(
                    "invoice_id",
                    tool.input_schema["required"],
                )

        asyncio.run(run())

    @patch(
        "backend.app.mcp.finance_mcp_server.get_invoice_evaluation"
    )
    def test_successful_tool_invocation(self, mock_evaluate):
        mock_evaluate.return_value = self.evaluation

        async def run():
            async with Client(mcp) as client:
                result = await client.call_tool(
                    "evaluate_finance_invoice",
                    {"invoice_id": "INV-10482"},
                )

                self.assertFalse(result.is_error)

                data = result.structured_content

                if "evaluation" not in data and "result" in data:
                    data = data["result"]

                self.assertEqual(data["invoice_id"], "INV-10482")
                self.assertEqual(
                    data["evaluation"]["evaluation_status"],
                    "BLOCKED",
                )
                self.assertTrue(data["read_only"])

        asyncio.run(run())

        mock_evaluate.assert_called_once_with("INV-10482")

    @patch(
        "backend.app.mcp.finance_mcp_server.get_invoice_evaluation"
    )
    def test_invalid_invoice_rejected(self, mock_evaluate):
        mock_evaluate.side_effect = ValueError(
            "Invalid invoice ID"
        )

        async def run():
            async with Client(mcp) as client:
                result = await client.call_tool(
                    "evaluate_finance_invoice",
                    {"invoice_id": "INVALID-123"},
                    raise_on_error=False,
                )

                self.assertTrue(result.is_error)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
