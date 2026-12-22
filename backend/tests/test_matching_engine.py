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

    def check_shared_line(self, received, invoiced, other):
        return evaluate_invoice_line(
            Decimal("100"), Decimal(received), Decimal(invoiced),
            Decimal("25"), Decimal("25"),
            other_invoiced_quantity=Decimal(other),
        )["exceptions"]

    def test_invoices_that_share_the_delivered_goods_match(self):
        self.assertEqual(self.check_shared_line("100", "60", "40"), [])

    def test_goods_billed_on_two_invoices_are_blocked(self):
        for received, invoiced, other in (
            ("100", "100", "100"), ("100", "60", "40.001"), ("50", "50", "50"),
        ):
            self.assertEqual(
                self.check_shared_line(received, invoiced, other),
                ["TOTAL_OVERBILLED"],
            )

    def test_total_is_reported_beside_the_invoice_own_problem(self):
        self.assertEqual(
            self.check_shared_line("50", "80", "10"),
            ["RECEIPT_SHORTAGE", "TOTAL_OVERBILLED"],
        )
        self.assertEqual(
            self.check_shared_line("100", "120", "10"),
            ["OVER_INVOICED", "TOTAL_OVERBILLED"],
        )

    def test_shortage_without_other_invoices_is_not_a_total_problem(self):
        self.assertEqual(self.check_shared_line("50", "80", "0"), ["RECEIPT_SHORTAGE"])


if __name__ == "__main__":
    unittest.main()
