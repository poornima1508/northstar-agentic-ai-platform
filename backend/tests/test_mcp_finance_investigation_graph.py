"""Tests for the MCP-powered LangGraph investigation."""

import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from backend.app.agents.mcp_finance_investigation_graph import (
    mcp_finance_graph,
)


class TestMCPFinanceInvestigationGraph(unittest.TestCase):

    def setUp(self):
        self.evaluation = {
            "invoice_id": "INV-10482",
            "evaluation_status": "BLOCKED",
            "line_count": 2,
            "lines": [
                {"exceptions": ["PRICE_EXCEPTION"]},
                {"exceptions": ["RECEIPT_SHORTAGE"]},
            ],
        }

    @patch(
        "backend.app.agents.finance_investigation_graph.LLMService"
    )
    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_successful_investigation(self, mock_fetch, mock_llm):
        mock_fetch.return_value = {
            "invoice_id": "INV-10482",
            "evaluation": self.evaluation,
            "read_only": True,
        }

        mock_llm.return_value.generate.return_value = (
            "Invoice blocked due to price and receipt exceptions."
        )
        mock_llm.return_value.model_name = "qwen3:4b-q4_K_M"

        async def run():
            return await mcp_finance_graph.ainvoke({
                "invoice_id": "INV-10482",
            })

        result = asyncio.run(run())

        self.assertEqual(
            result["evaluation"]["evaluation_status"],
            "BLOCKED",
        )
        self.assertEqual(result["evaluation"]["line_count"], 2)
        self.assertTrue(result["ai_explanation"])
        self.assertTrue(result["read_only"])

        mock_fetch.assert_awaited_once_with("INV-10482")
        mock_llm.return_value.generate.assert_called_once()

    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_empty_invoice_rejected(self, mock_fetch):
        async def run():
            return await mcp_finance_graph.ainvoke({
                "invoice_id": "   ",
            })

        with self.assertRaises(ValueError):
            asyncio.run(run())

        mock_fetch.assert_not_awaited()

    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_mcp_failure_stops_workflow(self, mock_fetch):
        mock_fetch.side_effect = RuntimeError(
            "MCP invoice evaluation failed."
        )

        async def run():
            return await mcp_finance_graph.ainvoke({
                "invoice_id": "INV-10482",
            })

        with self.assertRaises(RuntimeError):
            asyncio.run(run())

        mock_fetch.assert_awaited_once_with("INV-10482")


if __name__ == "__main__":
    unittest.main()
