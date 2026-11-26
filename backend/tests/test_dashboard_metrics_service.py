import unittest
from unittest.mock import patch

from backend.app.services.dashboard_metrics_service import count_blocked_invoices


class TestDashboardMetricsService(unittest.TestCase):

    @patch("backend.app.services.dashboard_metrics_service.evaluate_invoice")
    @patch("backend.app.services.dashboard_metrics_service.list_invoices")
    def test_counts_distinct_blocked_invoices(
        self, mock_list_invoices, mock_evaluate_invoice
    ):
        mock_list_invoices.return_value = {
            "items": [
                {"invoice_id": "INV-001"},
                {"invoice_id": "INV-002"},
                {"invoice_id": "INV-003"},
            ],
            "total": 3,
            "limit": 100,
            "offset": 0,
        }

        statuses = {
            "INV-001": "BLOCKED",
            "INV-002": "MATCHED",
            "INV-003": "BLOCKED",
        }

        mock_evaluate_invoice.side_effect = lambda invoice_id: {
            "invoice_id": invoice_id,
            "evaluation_status": statuses[invoice_id],
        }

        result = count_blocked_invoices()

        self.assertEqual(result, 2)
        self.assertEqual(mock_evaluate_invoice.call_count, 3)


    @patch("backend.app.services.dashboard_metrics_service.evaluate_invoice")
    @patch("backend.app.services.dashboard_metrics_service.list_invoices")
    def test_counts_blocked_invoices_across_pages(
        self, mock_list_invoices, mock_evaluate_invoice
    ):
        first_page = [
            {"invoice_id": f"INV-{i:03d}"}
            for i in range(100)
        ]

        second_page = [
            {"invoice_id": "INV-100"},
            {"invoice_id": "INV-101"},
        ]

        mock_list_invoices.side_effect = [
            {
                "items": first_page,
                "total": 102,
                "limit": 100,
                "offset": 0,
            },
            {
                "items": second_page,
                "total": 102,
                "limit": 100,
                "offset": 100,
            },
        ]

        def evaluate(invoice_id):
            return {
                "invoice_id": invoice_id,
                "evaluation_status": (
                    "BLOCKED"
                    if invoice_id in {"INV-000", "INV-100"}
                    else "MATCHED"
                ),
            }

        mock_evaluate_invoice.side_effect = evaluate

        result = count_blocked_invoices()

        self.assertEqual(result, 2)
        self.assertEqual(mock_evaluate_invoice.call_count, 102)
        self.assertEqual(mock_list_invoices.call_count, 2)

        mock_list_invoices.assert_any_call(limit=100, offset=0)
        mock_list_invoices.assert_any_call(limit=100, offset=100)


    @patch("backend.app.services.dashboard_metrics_service.evaluate_invoice")
    @patch("backend.app.services.dashboard_metrics_service.list_invoices")
    def test_propagates_invoice_evaluation_failure(
        self, mock_list_invoices, mock_evaluate_invoice
    ):
        mock_list_invoices.return_value = {
            "items": [{"invoice_id": "INV-001"}],
            "total": 1,
            "limit": 100,
            "offset": 0,
        }

        mock_evaluate_invoice.side_effect = ValueError(
            "No invoice lines found"
        )

        with self.assertRaises(ValueError):
            count_blocked_invoices()

    @patch("backend.app.services.dashboard_metrics_service.list_invoices")
    def test_rejects_incomplete_pagination(self, mock_list_invoices):
        mock_list_invoices.return_value = {
            "items": [],
            "total": 2,
            "limit": 100,
            "offset": 0,
        }

        with self.assertRaises(RuntimeError):
            count_blocked_invoices()


if __name__ == "__main__":
    unittest.main()
