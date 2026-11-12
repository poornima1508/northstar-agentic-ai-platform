"""Tests for the evidence-grounded Finance AI service."""

import unittest
from unittest.mock import MagicMock, patch

from backend.app.services.finance_ai_service import investigate_invoice
from backend.app.services.llm_service import LLMServiceError


class TestFinanceAIService(unittest.TestCase):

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

    @patch("backend.app.services.finance_ai_service.LLMService")
    @patch("backend.app.services.finance_ai_service.evaluate_invoice")
    def test_successful_investigation(self, mock_evaluate, mock_llm_class):
        mock_evaluate.return_value = self.evaluation

        mock_llm = MagicMock()
        mock_llm.model_name = "qwen3:4b-q4_K_M"
        mock_llm.generate.return_value = "Human review is required."
        mock_llm_class.return_value = mock_llm

        result = investigate_invoice("INV-10482")

        self.assertEqual(result["invoice_id"], "INV-10482")
        self.assertEqual(result["evaluation"]["evaluation_status"], "BLOCKED")
        self.assertEqual(result["evaluation"]["line_count"], 2)
        self.assertEqual(result["ai_explanation"], "Human review is required.")
        self.assertTrue(result["read_only"])

        mock_evaluate.assert_called_once_with("INV-10482")
        mock_llm.generate.assert_called_once()

        evidence = mock_llm.generate.call_args.kwargs["evidence"]
        self.assertIn("PRICE_EXCEPTION", evidence)
        self.assertIn("RECEIPT_SHORTAGE", evidence)

    @patch("backend.app.services.finance_ai_service.evaluate_invoice")
    def test_empty_invoice_id_rejected(self, mock_evaluate):
        with self.assertRaises(ValueError):
            investigate_invoice("   ")

        mock_evaluate.assert_not_called()

    @patch("backend.app.services.finance_ai_service.evaluate_invoice")
    def test_missing_invoice_propagates_error(self, mock_evaluate):
        mock_evaluate.side_effect = ValueError("No invoice lines found")

        with self.assertRaises(ValueError):
            investigate_invoice("INV-UNKNOWN")

    @patch("backend.app.services.finance_ai_service.LLMService")
    @patch("backend.app.services.finance_ai_service.evaluate_invoice")
    def test_llm_failure_propagates(self, mock_evaluate, mock_llm_class):
        mock_evaluate.return_value = self.evaluation

        mock_llm = MagicMock()
        mock_llm.generate.side_effect = LLMServiceError(
            "Unable to generate a response from the local model."
        )
        mock_llm_class.return_value = mock_llm

        with self.assertRaises(LLMServiceError):
            investigate_invoice("INV-10482")


if __name__ == "__main__":
    unittest.main()
