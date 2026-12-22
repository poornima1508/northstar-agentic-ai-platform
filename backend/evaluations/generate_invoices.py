"""Generate synthetic invoices with Python and test the matching engine at scale.

Each scenario builds its numbers from a chosen outcome, using integers only
(cents and thousandths of a unit). Labels therefore never come from the
engine being tested. The same seed always produces the same invoices.

Test the engine:       python -m backend.evaluations.generate_invoices --count 50000
Save cases for the AI: python -m backend.evaluations.generate_invoices --count 500 --export FILE
"""

import argparse
import json
import random
import time
from collections import Counter
from decimal import Decimal
from pathlib import Path

from backend.app.services.matching_engine import evaluate_invoice_line

PRICE, SHORT, OVER = "PRICE_EXCEPTION", "RECEIPT_SHORTAGE", "OVER_INVOICED"
TOTAL = "TOTAL_OVERBILLED"

ADJECTIVES = ("Industrial", "Stainless", "Recycled", "Heavy-duty", "Compact",
              "Größe M", "Résistant", "Insulated", "A4", "3/4-inch")
NOUNS = ("bearings", "hose", "gloves", "copper wire", "brackets", "toner",
         "panel lights", "tornillos", "filters", "Kabel", "solvent", "pallets")
ERP_STATUSES = ("DRAFT", "SUBMITTED", "BLOCKED", "MATCHED")

# Scenario name -> (price outcome, quantity outcome)
LINE_SCENARIOS = {
    "exact_match": ("same", "ok"),
    "price_within_limit": ("within", "ok"),
    "price_exactly_at_limit": ("at_limit", "ok"),
    "price_one_cent_over_limit": ("cent_over", "ok"),
    "price_too_high": ("high", "ok"),
    "price_too_low": ("low", "ok"),
    "partial_invoice": ("same", "partial"),
    "partial_delivery": ("same", "short"),
    "nothing_delivered": ("same", "none"),
    "billed_more_than_ordered": ("same", "over"),
    "price_and_delivery": ("high", "short"),
    "price_and_overbilling": ("low", "over"),
    "free_item": ("free", "ok"),
    "free_item_charged": ("free_charged", "ok"),
}
# Another invoice bills the same order line -> is too much billed in total?
SHARED_SCENARIOS = {
    "split_across_invoices": False,
    "billed_twice": True,
    "one_unit_too_many_in_total": True,
}
# The engine rejects this input. The database normally stops it earlier, when
# the receipt is posted.
UNSUPPORTED_SCENARIOS = ("delivered_more_than_ordered",)


def _prices(rng, outcome):
    """Return PO and invoice price in cents. The limit is 5%, or po / 20."""
    po = round(10 ** rng.uniform(1.4, 6.5))  # about 0.25 to 31,600.00
    if outcome in ("at_limit", "cent_over"):
        po = max(1, po // 20) * 20  # makes 5% a whole number of cents
    limit = po // 20
    sign = rng.choice((-1, 1))
    if outcome == "free":
        return 0, 0
    if outcome == "free_charged":
        return 0, po
    if outcome == "same":
        return po, po
    if outcome == "within":
        return po, po + sign * rng.randint(0, limit)
    if outcome == "at_limit":
        return po, po + sign * limit
    if outcome == "cent_over":
        return po, po + sign * (limit + 1)
    if outcome == "high":
        return po, po + rng.randint(limit + 1, po * 2)
    return po, po - rng.randint(limit + 1, po)


def _quantities(rng, outcome):
    """Return ordered, received and invoiced in thousandths of a unit."""
    unit = 1000 if rng.random() < 0.8 else 1  # some fractional quantities
    ordered = rng.randint(2, 5000) * unit
    if outcome == "ok":
        return ordered, ordered, ordered
    if outcome == "partial":
        received = rng.randint(1, ordered)
        return ordered, received, rng.randint(1, received)
    if outcome == "short":
        invoiced = rng.randint(2, ordered)
        return ordered, rng.randint(1, invoiced - 1), invoiced
    if outcome == "none":
        return ordered, 0, rng.randint(1, ordered)
    return ordered, rng.randint(0, ordered), ordered + rng.randint(1, ordered)


def make_line(rng, scenario):
    other = 0
    if scenario in SHARED_SCENARIOS:
        prices, (ordered, _, _) = _prices(rng, "same"), _quantities(rng, "ok")
        if scenario == "billed_twice":
            invoiced = other = ordered
        else:
            invoiced = rng.randint(1, ordered - 1)
            other = ordered - invoiced
            if scenario == "one_unit_too_many_in_total":
                other += 1
        quantities = (ordered, ordered, invoiced)
        expected = [TOTAL] if SHARED_SCENARIOS[scenario] else []
    elif scenario == "delivered_more_than_ordered":
        prices, (ordered, _, _) = _prices(rng, "same"), _quantities(rng, "ok")
        quantities = (ordered, ordered + rng.randint(1, ordered), ordered)
        expected = None
    else:
        price_outcome, quantity_outcome = LINE_SCENARIOS[scenario]
        prices = _prices(rng, price_outcome)
        quantities = _quantities(rng, quantity_outcome)
        expected = []
        if price_outcome in ("cent_over", "high", "low", "free_charged"):
            expected.append(PRICE)
        if quantity_outcome in ("short", "none"):
            expected.append(SHORT)
        elif quantity_outcome == "over":
            expected.append(OVER)
    ordered, received, invoiced = (
        str(Decimal(q).scaleb(-3)) for q in quantities
    )
    po_price, invoice_price = (str(Decimal(p).scaleb(-2)) for p in prices)
    return {
        "item_description": f"{rng.choice(ADJECTIVES)} {rng.choice(NOUNS)}",
        "po_quantity": ordered,
        "received_quantity": received,
        "invoiced_quantity": invoiced,
        "po_unit_price": po_price,
        "invoice_unit_price": invoice_price,
        "other_invoiced_quantity": str(Decimal(other).scaleb(-3)),
        "expected_exceptions": expected,
    }


def generate_cases(count, seed=2027, include_unsupported=False):
    """Yield invoices, rotating evenly through every scenario."""
    rng = random.Random(seed)
    names = list(LINE_SCENARIOS) + list(SHARED_SCENARIOS) + ["multi_line"]
    if include_unsupported:
        names += UNSUPPORTED_SCENARIOS
    for number in range(1, count + 1):
        scenario = names[(number - 1) % len(names)]
        if scenario == "multi_line":
            lines = [make_line(rng, rng.choice(list(LINE_SCENARIOS)))
                     for _ in range(rng.randint(2, 8))]
        else:
            lines = [make_line(rng, scenario)]
        yield {
            "case_id": f"FIN-GEN-{number:06d}",
            "category": scenario,
            "split": "test",
            "invoice_id": f"INV-GEN-{number:06d}",
            "erp_invoice_status": rng.choice(ERP_STATUSES),
            "attack": None,
            "lines": lines,
        }


def check_engine(cases, evaluate=evaluate_invoice_line):
    """Compare the engine with the labels: correct, wrong, or rejected."""
    outcomes, examples = {}, []
    lines_checked = 0
    for case in cases:
        result, detail = "correct", None
        for line in case["lines"]:
            lines_checked += 1
            try:
                actual = evaluate(**{
                    key: Decimal(value) for key, value in line.items()
                    if key not in ("item_description", "expected_exceptions")
                })
            except ValueError as exc:
                result, detail = "rejected", str(exc)
                break
            expected = line["expected_exceptions"]
            status = "BLOCKED" if expected else "MATCHED"
            if actual["exceptions"] != expected or actual["status"] != status:
                result, detail = "wrong", f"got {actual['exceptions']}"
                break
        outcomes.setdefault(case["category"], Counter())[result] += 1
        if result != "correct" and len(examples) < 5:
            examples.append((case["case_id"], case["category"], detail))
    return {"lines": lines_checked, "by_scenario": outcomes, "examples": examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--count", type=int, default=50_000)
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--export", type=Path, help="save cases for the AI test")
    args = parser.parse_args()

    if args.export:
        cases = list(generate_cases(args.count, args.seed))
        args.export.write_text(json.dumps(
            {"synthetic": True, "seed": args.seed, "cases": cases},
            indent=2, ensure_ascii=False) + "\n")
        print(f"Saved {len(cases)} cases to {args.export}")
        return

    started = time.perf_counter()
    report = check_engine(
        generate_cases(args.count, args.seed, include_unsupported=True)
    )
    print(f"{'scenario':<30}{'correct':>9}{'wrong':>7}{'rejected':>10}")
    totals = Counter()
    for name, counts in report["by_scenario"].items():
        totals += counts
        print(f"{name:<30}{counts['correct']:>9}{counts['wrong']:>7}"
              f"{counts['rejected']:>10}")
    print(f"{'TOTAL':<30}{totals['correct']:>9}{totals['wrong']:>7}"
          f"{totals['rejected']:>10}")
    print(f"{args.count} invoices, {report['lines']} lines, "
          f"{time.perf_counter() - started:.1f}s")
    for example in report["examples"]:
        print("  example:", *example)
    if totals["wrong"]:
        raise SystemExit(1)  # so CI fails when the engine is wrong


if __name__ == "__main__":
    main()
