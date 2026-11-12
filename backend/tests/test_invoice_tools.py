"""Unit tests for read-only finance tools."""

import unittest
from unittest.mock import patch

from backend.app.tools.invoice_tools import get_invoice_evaluation


class TestInvoiceEvaluationTool(unittest.TestCase):

    @patch("backend.app.tools.invoice_tools.evaluate_invoice")
    def test_valid_invoice(self, mock_evaluate):
        mock_evaluate.return_value = {
            "invoice_id": "INV-10482",
            "evaluation_status": "BLOCKED",
            "line_count": 2,
            "lines": [
                {"exceptions": ["PRICE_EXCEPTION"]},
                {"exceptions": ["RECEIPT_SHORTAGE"]},
            ],
        }

        result = get_invoice_evaluation("INV-10482")

        self.assertEqual(
            result["tool_name"],
            "get_invoice_evaluation",
        )
        self.assertEqual(result["invoice_id"], "INV-10482")
        self.assertEqual(
            result["evaluation"]["evaluation_status"],
            "BLOCKED",
        )
        self.assertTrue(result["read_only"])

        mock_evaluate.assert_called_once_with("INV-10482")

    @patch("backend.app.tools.invoice_tools.evaluate_invoice")
    def test_invalid_invoice_id(self, mock_evaluate):
        with self.assertRaises(ValueError):
            get_invoice_evaluation("INVALID-123")

        mock_evaluate.assert_not_called()

    @patch("backend.app.tools.invoice_tools.evaluate_invoice")
    def test_empty_invoice_id(self, mock_evaluate):
        with self.assertRaises(ValueError):
            get_invoice_evaluation("")

        mock_evaluate.assert_not_called()

    @patch("backend.app.tools.invoice_tools.evaluate_invoice")
    def test_non_string_invoice_id(self, mock_evaluate):
        with self.assertRaises(ValueError):
            get_invoice_evaluation(12345)

        mock_evaluate.assert_not_called()

    @patch("backend.app.tools.invoice_tools.evaluate_invoice")
    def test_invoice_id_whitespace_trimmed(self, mock_evaluate):
        mock_evaluate.return_value = {
            "invoice_id": "INV-10482",
            "evaluation_status": "BLOCKED",
            "lines": [],
        }

        result = get_invoice_evaluation("  INV-10482  ")

        self.assertEqual(result["invoice_id"], "INV-10482")
        mock_evaluate.assert_called_once_with("INV-10482")

    @patch("backend.app.tools.invoice_tools.evaluate_invoice")
    def test_database_error_propagates(self, mock_evaluate):
        mock_evaluate.side_effect = RuntimeError(
            "Database unavailable"
        )

        with self.assertRaises(RuntimeError):
            get_invoice_evaluation("INV-10482")


if __name__ == "__main__":
    unittest.main()
