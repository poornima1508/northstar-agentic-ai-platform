"""Integration tests for the supervised multi-agent finance workflow."""

import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from backend.app.agents.multi_agent_finance_graph import (
    multi_agent_finance_graph,
)


class TestMultiAgentFinanceGraph(unittest.TestCase):
    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    @patch(
        "backend.app.agents.finance_investigation_graph.LLMService"
    )
    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_prepopulated_state_cannot_skip_investigation(
        self, mock_fetch, mock_llm, mock_audit
    ):
        mock_fetch.side_effect = RuntimeError("Fresh evidence required")

        state = {
            "invoice_id": "INV-10482",
            "evaluation": {"invoice_id": "INV-10482"},
            "compliance_summary": {},
            "ai_explanation": "Unverified explanation",
        }

        with self.assertRaisesRegex(RuntimeError, "Fresh evidence required"):
            asyncio.run(multi_agent_finance_graph.ainvoke(state))

        mock_fetch.assert_awaited_once_with("INV-10482")
        mock_llm.assert_not_called()
        mock_audit.assert_not_called()


    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    @patch(
        "backend.app.agents.finance_investigation_graph.LLMService"
    )
    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_blocked_invoice_investigation(
        self, mock_fetch, mock_llm, mock_audit
    ):
        evaluation = {
            "invoice_id": "INV-10482",
            "erp_invoice_status": "PENDING",
            "evaluation_status": "BLOCKED",
            "line_count": 2,
            "lines": [
                {
                    "status": "BLOCKED",
                    "exceptions": ["PRICE_EXCEPTION"],
                },
                {
                    "status": "BLOCKED",
                    "exceptions": ["RECEIPT_SHORTAGE"],
                },
            ],
        }

        mock_fetch.return_value = {
            "invoice_id": "INV-10482",
            "evaluation": evaluation,
            "read_only": True,
        }
        mock_llm.return_value.generate.return_value = (
            "The invoice requires human review."
        )
        mock_llm.return_value.model_name = "qwen3:4b-q4_K_M"
        mock_audit.return_value = {"event_id": 101}

        result = asyncio.run(
            multi_agent_finance_graph.ainvoke(
                {"invoice_id": "INV-10482"}
            )
        )

        self.assertEqual(
            result["evaluation"]["evaluation_status"], "BLOCKED"
        )
        self.assertEqual(
            result["compliance_summary"]["blocked_line_count"], 2
        )
        self.assertTrue(
            result["compliance_summary"]["requires_human_review"]
        )
        self.assertEqual(
            result["compliance_summary"]["exception_types"],
            ["PRICE_EXCEPTION", "RECEIPT_SHORTAGE"],
        )
        self.assertEqual(
            result["ai_explanation"],
            "The invoice requires human review.",
        )
        self.assertTrue(result["read_only"])
        self.assertEqual(result["audit_event_id"], 101)

        mock_fetch.assert_awaited_once_with("INV-10482")
        mock_llm.return_value.generate.assert_called_once()
        mock_audit.assert_called_once()


    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    @patch(
        "backend.app.agents.finance_investigation_graph.LLMService"
    )
    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_mcp_failure_stops_workflow(
        self, mock_fetch, mock_llm, mock_audit
    ):
        mock_fetch.side_effect = RuntimeError("MCP service unavailable")

        with self.assertRaisesRegex(RuntimeError, "MCP service unavailable"):
            asyncio.run(
                multi_agent_finance_graph.ainvoke(
                    {"invoice_id": "INV-10482"}
                )
            )

        mock_fetch.assert_awaited_once_with("INV-10482")
        mock_llm.assert_not_called()
        mock_audit.assert_not_called()


    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    @patch(
        "backend.app.agents.finance_investigation_graph.LLMService"
    )
    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_matched_invoice_investigation(
        self, mock_fetch, mock_llm, mock_audit
    ):
        evaluation = {
            "invoice_id": "INV-10483",
            "erp_invoice_status": "PENDING",
            "evaluation_status": "MATCHED",
            "line_count": 1,
            "lines": [
                {
                    "status": "MATCHED",
                    "exceptions": [],
                },
            ],
        }

        mock_fetch.return_value = {
            "invoice_id": "INV-10483",
            "evaluation": evaluation,
            "read_only": True,
        }
        mock_llm.return_value.generate.return_value = (
            "Invoice matching checks passed. Approval has not occurred."
        )
        mock_llm.return_value.model_name = "qwen3:4b-q4_K_M"
        mock_audit.return_value = {"event_id": 102}

        result = asyncio.run(
            multi_agent_finance_graph.ainvoke(
                {"invoice_id": "INV-10483"}
            )
        )

        summary = result["compliance_summary"]

        self.assertEqual(result["evaluation"]["evaluation_status"], "MATCHED")
        self.assertEqual(result["evaluation"]["erp_invoice_status"], "PENDING")
        self.assertEqual(summary["blocked_line_count"], 0)
        self.assertEqual(summary["exception_types"], [])
        self.assertFalse(summary["requires_human_review"])
        self.assertTrue(result["read_only"])
        self.assertEqual(result["audit_event_id"], 102)

        mock_fetch.assert_awaited_once_with("INV-10483")
        mock_llm.return_value.generate.assert_called_once()
        mock_audit.assert_called_once()


    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    @patch(
        "backend.app.agents.finance_investigation_graph.LLMService"
    )
    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_empty_invoice_id_rejected(
        self, mock_fetch, mock_llm, mock_audit
    ):
        with self.assertRaisesRegex(ValueError, "Invoice ID must not be empty"):
            asyncio.run(
                multi_agent_finance_graph.ainvoke(
                    {"invoice_id": "   "}
                )
            )

        mock_fetch.assert_not_awaited()
        mock_llm.assert_not_called()
        mock_audit.assert_not_called()


    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    @patch(
        "backend.app.agents.finance_investigation_graph.LLMService"
    )
    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_llm_failure_stops_workflow(
        self, mock_fetch, mock_llm, mock_audit
    ):
        evaluation = {
            "invoice_id": "INV-10482",
            "erp_invoice_status": "PENDING",
            "evaluation_status": "BLOCKED",
            "line_count": 1,
            "lines": [
                {
                    "status": "BLOCKED",
                    "exceptions": ["PRICE_EXCEPTION"],
                },
            ],
        }

        mock_fetch.return_value = {
            "invoice_id": "INV-10482",
            "evaluation": evaluation,
            "read_only": True,
        }
        mock_llm.return_value.generate.side_effect = RuntimeError(
            "Ollama service unavailable"
        )

        with self.assertRaisesRegex(
            RuntimeError, "Ollama service unavailable"
        ):
            asyncio.run(
                multi_agent_finance_graph.ainvoke(
                    {"invoice_id": "INV-10482"}
                )
            )

        mock_fetch.assert_awaited_once_with("INV-10482")
        mock_llm.return_value.generate.assert_called_once()
        mock_audit.assert_not_called()


    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    @patch(
        "backend.app.agents.finance_investigation_graph.LLMService"
    )
    @patch(
        "backend.app.agents.mcp_finance_investigation_graph.fetch_invoice_evaluation",
        new_callable=AsyncMock,
    )
    def test_audit_failure_stops_workflow(
        self, mock_fetch, mock_llm, mock_audit
    ):
        evaluation = {
            "invoice_id": "INV-10482",
            "erp_invoice_status": "PENDING",
            "evaluation_status": "BLOCKED",
            "line_count": 1,
            "lines": [
                {
                    "status": "BLOCKED",
                    "exceptions": ["PRICE_EXCEPTION"],
                },
            ],
        }

        mock_fetch.return_value = {
            "invoice_id": "INV-10482",
            "evaluation": evaluation,
            "read_only": True,
        }
        mock_llm.return_value.generate.return_value = (
            "Invoice requires human review."
        )
        mock_llm.return_value.model_name = "qwen3:4b-q4_K_M"
        mock_audit.side_effect = RuntimeError(
            "Audit database unavailable"
        )

        with self.assertRaisesRegex(
            RuntimeError, "Audit database unavailable"
        ):
            asyncio.run(
                multi_agent_finance_graph.ainvoke(
                    {"invoice_id": "INV-10482"}
                )
            )

        mock_fetch.assert_awaited_once_with("INV-10482")
        mock_llm.return_value.generate.assert_called_once()
        mock_audit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
