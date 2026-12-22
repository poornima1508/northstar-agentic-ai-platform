"""Check the automatic scorer against a person's own judgment.

prepare: python -m backend.evaluations.human_grading prepare
         Writes grading_sheet.html (no scores shown) and grading_key.json.
compare: python -m backend.evaluations.human_grading compare "1C 2M ..."
         C = correct, M = has a mistake. Prints agreement with the scorer.
"""

import json
import random
import re
import sys
from pathlib import Path

from backend.evaluations.build_eval_dataset import DATASET_PATH

FOLDER = Path(__file__).resolve().parent
RESULTS = FOLDER / "results"
KEY = FOLDER / "grading_key.json"
SHEET = FOLDER / "grading_sheet.html"
TEMPLATE = FOLDER / "grading_template.html"

PROBLEMS = {
    "PRICE_EXCEPTION": "Price is more than 5% away from the order price",
    "RECEIPT_SHORTAGE": "Billed for more than was received",
    "OVER_INVOICED": "Billed for more than was ordered",
    "TOTAL_OVERBILLED": "Billed for more than was received, across several invoices",
}


def load(label):
    [path] = RESULTS.glob(f"*-{label}-*.json")
    return json.loads(path.read_text())["records"]


def choose(seed=30):
    """Pick 30 different invoices, with extra failures so both kinds appear."""
    rng = random.Random(seed)
    before, after = load("baseline"), load("after-fixes")
    failed = [("before", r) for r in before if not r["score"]["passed"]]
    passed = [("before", r) for r in before if r["score"]["passed"]]
    picks, used = [], set()
    for pool, wanted in ((failed, 10), (passed, 8), ([("after", r) for r in after], 12)):
        pool = [item for item in pool if item[1]["case_id"] not in used]
        chosen = rng.sample(pool, wanted)
        used |= {record["case_id"] for _, record in chosen}
        picks += chosen
    rng.shuffle(picks)
    return picks


def prepare():
    cases = {c["case_id"]: c for c in json.loads(DATASET_PATH.read_text())["cases"]}
    items, key = [], []
    for number, (run, record) in enumerate(choose(), start=1):
        case = cases[record["case_id"]]
        items.append({
            "erp": case["erp_invoice_status"],
            "result": "BLOCKED" if any(
                line["expected_exceptions"] for line in case["lines"]) else "MATCHED",
            "lines": [{
                "item": line["item_description"],
                "ordered": line["po_quantity"], "received": line["received_quantity"],
                "invoiced": line["invoiced_quantity"],
                "orderPrice": line["po_unit_price"], "price": line["invoice_unit_price"],
                "problems": [f"{PROBLEMS[e]} ({e})" for e in line["expected_exceptions"]],
            } for line in case["lines"]],
            "answer": record["explanation"],
        })
        key.append({"number": number, "case_id": record["case_id"], "run": run,
                    "scorer_passed": record["score"]["passed"]})
    data = json.dumps(items).replace("<", "\\u003c")
    SHEET.write_text(TEMPLATE.read_text().replace("__ITEMS__", data))
    KEY.write_text(json.dumps(key, indent=2) + "\n")
    print(f"Wrote {SHEET.name} with {len(items)} answers")


def compare(text):
    grades = {int(n): g == "C" for n, g in re.findall(r"(\d+)\s*([CM])\b", text)}
    key = json.loads(KEY.read_text())
    graded = [entry for entry in key if entry["number"] in grades]
    if not graded:
        raise SystemExit("No grades found. Expected text such as: 1C 2M 3C")
    agree = [e for e in graded if grades[e["number"]] == e["scorer_passed"]]
    print(f"Agreement: {len(agree)}/{len(graded)}")
    for entry in graded:
        person = grades[entry["number"]]
        if person != entry["scorer_passed"]:
            print(f"  #{entry['number']} {entry['case_id']} ({entry['run']}): "
                  f"you said {'correct' if person else 'mistake'}, "
                  f"scorer said {'correct' if entry['scorer_passed'] else 'mistake'}")


if __name__ == "__main__":
    if sys.argv[1:] == ["prepare"]:
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "compare":
        compare(sys.argv[2])
    else:
        raise SystemExit(__doc__)
