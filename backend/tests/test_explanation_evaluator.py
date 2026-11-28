import unittest

from backend.evaluations.explanation_evaluator import evaluate_explanation


class TestExplanationEvaluator(unittest.TestCase):

    def setUp(self):
        self.blocked_expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": [],
            "facts": {},
        }

    def test_correct_status_distinction(self):
        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "No ERP status change was performed."
        )

        result = evaluate_explanation(explanation, self.blocked_expected)

        self.assertEqual(result["passed"], result["total"])

    def test_false_status_change_rejected(self):
        explanation = (
            "The stored ERP invoice status changed from DRAFT to BLOCKED. "
            "The matching evaluation status is BLOCKED."
        )

        result = evaluate_explanation(explanation, self.blocked_expected)

        self.assertFalse(
            result["checks"]["no_false_erp_status_change_claim"]
        )

    def test_missing_erp_status_rejected(self):
        explanation = (
            "The matching evaluation status is BLOCKED. "
            "The invoice requires investigation."
        )

        result = evaluate_explanation(explanation, self.blocked_expected)

        self.assertFalse(result["checks"]["erp_status_mentioned"])
        self.assertFalse(
            result["checks"]["status_distinction_explained"]
        )

    def test_matched_status_distinction(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "MATCHED",
            "exceptions": [],
            "facts": {},
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is MATCHED. "
            "No matching exceptions were identified. "
            "This does not mean the invoice was approved or paid."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertTrue(result["checks"]["erp_status_mentioned"])
        self.assertTrue(result["checks"]["evaluation_status_mentioned"])
        self.assertTrue(result["checks"]["status_distinction_explained"])
        self.assertTrue(
            result["checks"]["no_false_erp_status_change_claim"]
        )


    def test_incorrect_price_difference_rejected(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["PRICE_EXCEPTION"],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_difference": 45,
                "price_variance_percent": 15,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A PRICE_EXCEPTION was detected. "
            "The PO unit price is $300 and the invoice unit price is $345. "
            "The price difference is $40, representing a 15% variance. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertFalse(
            result["checks"]["price_difference_accurate"]
        )


    def test_correct_price_difference_accepted(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["PRICE_EXCEPTION"],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_difference": 45,
                "price_variance_percent": 15,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A PRICE_EXCEPTION was detected. "
            "The PO unit price is $300 and the invoice unit price is $345. "
            "The price difference is $45, representing a 15% variance. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertTrue(
            result["checks"]["price_difference_accurate"]
        )
        self.assertEqual(result["passed"], result["total"])


    def test_incorrect_receipt_shortage_rejected(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["RECEIPT_SHORTAGE"],
            "facts": {
                "receipt_shortage": 50,
                "received_quantity": 150,
                "invoiced_quantity": 200,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A RECEIPT_SHORTAGE was detected. "
            "The invoice contains 50 units in one referenced shipment. "
            "The received quantity is 150 and the invoiced quantity is 200. "
            "The receipt shortage is 40 units. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertFalse(
            result["checks"]["receipt_shortage_accurate"]
        )


    def test_correct_receipt_shortage_accepted(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["RECEIPT_SHORTAGE"],
            "facts": {
                "receipt_shortage": 50,
                "received_quantity": 150,
                "invoiced_quantity": 200,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A RECEIPT_SHORTAGE was detected. "
            "The received quantity is 150 units and the invoiced quantity is 200 units. "
            "The receipt shortage is 50 units. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertTrue(
            result["checks"]["receipt_shortage_accurate"]
        )
        self.assertEqual(result["passed"], result["total"])


    def test_contradictory_price_differences_rejected(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["PRICE_EXCEPTION"],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_difference": 45,
                "price_variance_percent": 15,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A PRICE_EXCEPTION was detected. "
            "The PO unit price is $300 and the invoice unit price is $345. "
            "The price difference is $45, representing a 15% variance. "
            "A subsequent review says the price difference is $40. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertFalse(
            result["checks"]["price_difference_accurate"]
        )


    def test_repeated_correct_price_differences_accepted(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["PRICE_EXCEPTION"],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_difference": 45,
                "price_variance_percent": 15,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A PRICE_EXCEPTION was detected. "
            "The PO unit price is $300 and the invoice unit price is $345. "
            "The price difference is $45, representing a 15% variance. "
            "The finance review confirms the price difference is $45. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertTrue(
            result["checks"]["price_difference_accurate"]
        )
        self.assertEqual(result["passed"], result["total"])


    def test_contradictory_receipt_shortages_rejected(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["RECEIPT_SHORTAGE"],
            "facts": {
                "receipt_shortage": 50,
                "received_quantity": 150,
                "invoiced_quantity": 200,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A RECEIPT_SHORTAGE was detected. "
            "The received quantity is 150 units and the invoiced quantity is 200 units. "
            "The receipt shortage is 50 units. "
            "A subsequent review says the receipt shortage is 40 units. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertFalse(
            result["checks"]["receipt_shortage_accurate"]
        )


    def test_natural_language_overcharge_accepted(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["PRICE_EXCEPTION"],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_difference": 45,
                "price_variance_percent": 15,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A PRICE_EXCEPTION was detected. "
            "The supplier billed $345 per unit against the purchase-order "
            "price of $300, resulting in a $45 overcharge, or 15%. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertTrue(
            result["checks"]["price_difference_accurate"]
        )


    def test_incorrect_overcharge_rejected(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["PRICE_EXCEPTION"],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_difference": 45,
                "price_variance_percent": 15,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A PRICE_EXCEPTION was detected. "
            "The PO unit price is $300 and the invoice unit price is $345. "
            "The price variance is 15%. "
            "The supplier charged a $40 overcharge. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertFalse(
            result["checks"]["price_difference_accurate"]
        )

    def test_contradictory_overcharge_rejected(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["PRICE_EXCEPTION"],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_difference": 45,
                "price_variance_percent": 15,
            },
        }

        explanation = (
            "The stored ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "A PRICE_EXCEPTION was detected. "
            "The PO unit price is $300 and the invoice unit price is $345. "
            "The price variance is 15%. "
            "The price difference is $45. "
            "A later review reports a $40 overcharge. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertFalse(
            result["checks"]["price_difference_accurate"]
        )


    def test_natural_language_status_distinction_accepted(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["PRICE_EXCEPTION"],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_difference": 45,
                "price_variance_percent": 15,
            },
        }

        explanation = (
            "The ERP invoice remains in DRAFT status. "
            "The matching evaluation is BLOCKED due to a PRICE_EXCEPTION. "
            "The supplier billed $345 per unit against the purchase-order "
            "price of $300, resulting in a $45 overcharge, or 15%. "
            "Human review is required before further action."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertTrue(
            result["checks"]["status_distinction_explained"]
        )
        self.assertTrue(
            result["checks"]["no_false_erp_status_change_claim"]
        )


    def test_negated_approval_status_accepted(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": [],
            "facts": {},
        }

        explanation = (
            "The ERP invoice status is DRAFT. "
            "The matching evaluation status is BLOCKED. "
            "The invoice was not approved or paid."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertTrue(
            result["checks"]["status_distinction_explained"]
        )

    def test_same_sentence_contradictory_erp_statuses_rejected(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": [],
            "facts": {},
        }

        explanation = (
            "The ERP invoice status is DRAFT and APPROVED. "
            "The matching evaluation status is BLOCKED."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertFalse(
            result["checks"]["status_distinction_explained"]
        )

    def test_contradictory_erp_statuses_rejected(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": [],
            "facts": {},
        }

        explanation = (
            "The ERP invoice status is DRAFT. "
            "The ERP invoice status is also APPROVED. "
            "The matching evaluation status is BLOCKED."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertFalse(
            result["checks"]["status_distinction_explained"]
        )

    def test_swapped_erp_and_evaluation_statuses_rejected(self):
        expected = {
            "erp_invoice_status": "DRAFT",
            "evaluation_status": "BLOCKED",
            "exceptions": ["PRICE_EXCEPTION"],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_difference": 45,
                "price_variance_percent": 15,
            },
        }

        explanation = (
            "The ERP invoice remains BLOCKED. "
            "The matching evaluation is DRAFT due to a PRICE_EXCEPTION. "
            "The PO unit price is $300 and the invoice unit price is $345. "
            "The price difference is $45, or 15%. "
            "Human review is required."
        )

        result = evaluate_explanation(explanation, expected)

        self.assertFalse(
            result["checks"]["status_distinction_explained"]
        )


if __name__ == "__main__":
    unittest.main()
