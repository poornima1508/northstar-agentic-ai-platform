import unittest
from decimal import Decimal

from backend.app.services.matching_engine import (
    check_price_variance,
    check_quantity_match,
    evaluate_invoice_line,
)


class TestMatchingEngine(unittest.TestCase):

    def test_price_exception(self):
        result = check_price_variance(
            Decimal("300"),
            Decimal("345"),
        )
        self.assertEqual(result["status"], "PRICE_EXCEPTION")
        self.assertEqual(result["variance_percent"], Decimal("15"))

    def test_price_within_tolerance(self):
        result = check_price_variance(
            Decimal("100"),
            Decimal("104"),
        )
        self.assertEqual(result["status"], "PASS")

    def test_receipt_shortage(self):
        result = check_quantity_match(
            Decimal("200"),
            Decimal("150"),
            Decimal("200"),
        )
        self.assertEqual(result["status"], "RECEIPT_SHORTAGE")
        self.assertEqual(
            result["missing_receipt_quantity"],
            Decimal("50"),
        )

    def test_quantity_match(self):
        result = check_quantity_match(
            Decimal("100"),
            Decimal("100"),
            Decimal("100"),
        )
        self.assertEqual(result["status"], "PASS")

    def test_over_invoiced(self):
        result = check_quantity_match(
            Decimal("100"),
            Decimal("100"),
            Decimal("120"),
        )
        self.assertEqual(result["status"], "OVER_INVOICED")

    def test_combined_price_exception(self):
        result = evaluate_invoice_line(
            Decimal("100"),
            Decimal("100"),
            Decimal("100"),
            Decimal("300"),
            Decimal("345"),
        )
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("PRICE_EXCEPTION", result["exceptions"])

    def test_combined_receipt_shortage(self):
        result = evaluate_invoice_line(
            Decimal("200"),
            Decimal("150"),
            Decimal("200"),
            Decimal("100"),
            Decimal("100"),
        )
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn("RECEIPT_SHORTAGE", result["exceptions"])


if __name__ == "__main__":
    unittest.main()
