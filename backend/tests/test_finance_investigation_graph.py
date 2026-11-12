"""Automated tests for the LangGraph finance workflow."""

import unittest
from unittest.mock import MagicMock, patch

from backend.app.agents.finance_investigation_graph import (
    finance_investigation_graph,
)


class TestFinanceInvestigationGraph(unittest.TestCase):

    def setUp(self):
        self.evaluation = {
            "invoice_id": "INV-10482",
            "evaluation_status": "BLOCKED",
            "line_count": 2,
            "lines": [
                {
                    "item_description": "Industrial Steel Sheets",
                    "status": "BLOCKED",
                    "exceptions": ["PRICE_EXCEPTION"],
                },
                {
                    "item_description": "Precision Steel Rods",
                    "status": "BLOCKED",
                    "exceptions": ["RECEIPT_SHORTAGE"],
                },
            ],
        }

    @patch(
        "backend.app.agents.finance_investigation_graph.LLMService"
    )
    @patch(
        "backend.app.agents.finance_investigation_graph.get_invoice_evaluation"
    )
    def test_successful_graph_execution(self, mock_evaluate, mock_llm_class):
        mock_evaluate.return_value = {
            "tool_name": "get_invoice_evaluation",
            "invoice_id": "INV-10482",
            "evaluation": self.evaluation,
            "read_only": True,
        }

        mock_llm = MagicMock()
        mock_llm.model_name = "qwen3:4b-q4_K_M"
        mock_llm.generate.return_value = "Human review required."
        mock_llm_class.return_value = mock_llm

        result = finance_investigation_graph.invoke({
            "invoice_id": "INV-10482"
        })

        self.assertEqual(result["evaluation"]["evaluation_status"], "BLOCKED")
        self.assertEqual(result["evaluation"]["line_count"], 2)
        self.assertEqual(result["ai_explanation"], "Human review required.")
        self.assertTrue(result["read_only"])

        mock_evaluate.assert_called_once_with("INV-10482")
        mock_llm.generate.assert_called_once()

        evidence = mock_llm.generate.call_args.kwargs["evidence"]
        self.assertIn("PRICE_EXCEPTION", evidence)
        self.assertIn("RECEIPT_SHORTAGE", evidence)

    @patch(
        "backend.app.agents.finance_investigation_graph.get_invoice_evaluation"
    )
    def test_empty_invoice_id_rejected(self, mock_evaluate):
        with self.assertRaises(ValueError):
            finance_investigation_graph.invoke({"invoice_id": "   "})

        mock_evaluate.assert_not_called()

    @patch(
        "backend.app.agents.finance_investigation_graph.get_invoice_evaluation"
    )
    def test_missing_invoice_stops_workflow(self, mock_evaluate):
        mock_evaluate.side_effect = ValueError("Invoice not found")

        with self.assertRaises(ValueError):
            finance_investigation_graph.invoke({
                "invoice_id": "INV-UNKNOWN"
            })


if __name__ == "__main__":
    unittest.main()
