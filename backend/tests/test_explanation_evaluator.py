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


if __name__ == "__main__":
    unittest.main()
