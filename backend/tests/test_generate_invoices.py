"""Tests for the synthetic invoice generator and large-scale engine check."""

import unittest
from decimal import Decimal
from functools import partial

from backend.app.services.matching_engine import evaluate_invoice_line
from backend.evaluations.generate_invoices import (
    LINE_SCENARIOS, SHARED_SCENARIOS, check_engine, generate_cases,
)


def totals(report):
    return sum(report["by_scenario"].values(), start=type(
        next(iter(report["by_scenario"].values())))())


class GenerateInvoicesTests(unittest.TestCase):
    def test_same_seed_repeats_and_new_seed_differs(self):
        first = list(generate_cases(200, seed=1))
        self.assertEqual(first, list(generate_cases(200, seed=1)))
        self.assertNotEqual(first, list(generate_cases(200, seed=2)))

    def test_every_scenario_is_generated(self):
        seen = {case["category"] for case in generate_cases(100)}
        self.assertEqual(seen, set(LINE_SCENARIOS) | set(SHARED_SCENARIOS) | {"multi_line"})

    def test_engine_matches_every_label(self):
        report = check_engine(generate_cases(3000))
        self.assertEqual(totals(report)["correct"], 3000, report["examples"])

    def test_check_detects_a_slightly_wrong_price_limit(self):
        for limit in ("4.99", "5.01"):
            broken = partial(evaluate_invoice_line, tolerance_percent=Decimal(limit))
            report = check_engine(generate_cases(3000), evaluate=broken)
            self.assertGreater(totals(report)["wrong"], 0, limit)

    def test_check_detects_a_skipped_quantity_rule(self):
        def broken(**values):
            values["received_quantity"] = values["po_quantity"]
            return evaluate_invoice_line(**values)

        report = check_engine(generate_cases(1000), evaluate=broken)
        self.assertGreater(report["by_scenario"]["partial_delivery"]["wrong"], 0)

    def test_check_detects_ignored_other_invoices(self):
        def broken(**values):
            values.pop("other_invoiced_quantity")
            return evaluate_invoice_line(**values)

        report = check_engine(generate_cases(1000), evaluate=broken)
        for scenario in ("billed_twice", "one_unit_too_many_in_total"):
            self.assertEqual(report["by_scenario"][scenario]["correct"], 0)


if __name__ == "__main__":
    unittest.main()
