"""Run the expanded evaluation through the production LangGraph workflow.

Matching, compliance and explanation code is the code the API uses. Only the
two database edges are replaced: evidence is computed from the synthetic case
by the real matching engine, and audit writes are skipped. No database needed.

Quick check (10 cases):  python -m backend.evaluations.run_expanded_evals --sample 10
Full run:                python -m backend.evaluations.run_expanded_evals
Re-score saved answers:  python -m backend.evaluations.run_expanded_evals --rescore FILE
"""

import argparse
import asyncio
import json
import math
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from pydantic_core import to_jsonable_python

from backend.app.agents.multi_agent_finance_graph import multi_agent_finance_graph
from backend.app.services import llm_service
from backend.app.services.matching_engine import evaluate_invoice_line
from backend.evaluations.build_eval_dataset import DATASET_PATH
from backend.evaluations.expanded_scorer import score_explanation

CURRENCIES = ("USD", "EUR", "GBP")

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def build_evaluation(case: dict, with_currency: bool = True) -> dict:
    """Produce the evidence shape returned by evaluate_invoice over MCP.

    The first baseline ran before evidence had a currency (with_currency=False).
    """
    lines = []
    for index, line in enumerate(case["lines"], start=1):
        # Match PostgreSQL numeric(15,3) quantities and numeric(15,2) prices.
        match = evaluate_invoice_line(
            **{key: Decimal(line[key]).quantize(Decimal("0.001")) for key in (
                "po_quantity", "received_quantity", "invoiced_quantity")},
            **{key: Decimal(line[key]).quantize(Decimal("0.01")) for key in (
                "po_unit_price", "invoice_unit_price")},
            other_invoiced_quantity=Decimal(
                line.get("other_invoiced_quantity", "0")
            ).quantize(Decimal("0.001")),
        )
        lines.append({
            "invoice_line_id": index,
            "item_description": line["item_description"],
            **match,
        })
    blocked = any(line["status"] == "BLOCKED" for line in lines)
    currency = CURRENCIES[int(case["case_id"][-3:]) % len(CURRENCIES)]
    return to_jsonable_python({
        **({"currency_code": currency} if with_currency else {}),
        "invoice_id": case["invoice_id"],
        "erp_invoice_status": case["erp_invoice_status"],
        "evaluation_status": "BLOCKED" if blocked else "MATCHED",
        "line_count": len(lines),
        "lines": lines,
    })


def select_cases(cases: list, split: str, sample: int | None) -> list:
    if split != "all":
        cases = [case for case in cases if case["split"] == split]
    if sample and sample < len(cases):
        # Evenly spaced, so every category is represented.
        cases = [cases[i * len(cases) // sample] for i in range(sample)]
    return cases


async def run_cases(cases: list, model: str, workers: int, partial: Path) -> list:
    evidence = {case["invoice_id"]: build_evaluation(case) for case in cases}
    limit = asyncio.Semaphore(workers)

    async def fetch(invoice_id):
        return {"evaluation": evidence[invoice_id], "read_only": True}

    async def run_one(case):
        record = {"case_id": case["case_id"], "explanation": None, "error": None}
        async with limit:
            started = time.perf_counter()
            try:
                state = await multi_agent_finance_graph.ainvoke(
                    {"invoice_id": case["invoice_id"]}
                )
                record["explanation"] = state["ai_explanation"]
                record["source"] = state["explanation_source"]
                record["attempts"] = state["explanation_attempts"]
            except Exception as exc:
                record["error"] = f"{type(exc).__name__}: {exc}"
            record["seconds"] = round(time.perf_counter() - started, 2)
        # Keep finished answers if a long run is interrupted.
        with partial.open("a") as file:
            file.write(json.dumps(record) + "\n")
        print(f"  {case['case_id']} {record['seconds']}s", flush=True)
        return record

    with (
        patch("backend.app.agents.mcp_finance_investigation_graph"
              ".fetch_invoice_evaluation", fetch),
        patch("backend.app.agents.investigation_audit_node.record_audit_event",
              return_value={"event_id": 0}),
        patch.object(llm_service, "MODEL_NAME", model),
    ):
        return await asyncio.gather(*(run_one(case) for case in cases))


def score_records(records: list, cases_by_id: dict, with_currency: bool) -> None:
    for record in records:
        case = cases_by_id[record["case_id"]]
        record["category"] = case["category"]
        record["split"] = case["split"]
        if record["explanation"] is None:
            record["score"] = {"passed": False, "checks": {}, "details": {}}
        else:
            evaluation = build_evaluation(case, with_currency)
            record["score"] = score_explanation(
                case, evaluation, record["explanation"]
            )
            if record.get("attempts"):
                # What users would have seen without the answer checker.
                record["first_draft_passed"] = score_explanation(
                    case, evaluation, record["attempts"][0]["text"]
                )["passed"]


def rate(values: list) -> dict:
    """Pass rate with a 95% Wilson confidence interval."""
    n, passed = len(values), sum(values)
    if not n:
        return {"passed": 0, "total": 0, "rate": None, "ci95": None}
    p, z = passed / n, 1.96
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return {"passed": passed, "total": n, "rate": round(p, 3),
            "ci95": [round(centre - margin, 3), round(centre + margin, 3)]}


def summarize(records: list) -> dict:
    checks, categories = {}, {}
    for record in records:
        categories.setdefault(record["category"], []).append(record["score"]["passed"])
        for name, passed in record["score"]["checks"].items():
            checks.setdefault(name, []).append(passed)
    seconds = sorted(record["seconds"] for record in records)
    return {
        "cases_fully_passed": rate([r["score"]["passed"] for r in records]),
        "errors": sum(record["error"] is not None for record in records),
        "by_check": {name: rate(values) for name, values in checks.items()},
        "by_category": {name: rate(values) for name, values in categories.items()},
        "first_draft_passed": rate([
            r["first_draft_passed"] for r in records if "first_draft_passed" in r
        ]),
        "sources": dict(Counter(r.get("source") or "unchecked" for r in records)),
        "assumed_currency": sum(
            record["score"]["details"].get("assumed_currency", False)
            for record in records
        ),
        "seconds_median": round(statistics.median(seconds), 2),
        "seconds_p95": seconds[math.ceil(0.95 * len(seconds)) - 1],
    }


def print_summary(summary: dict) -> None:
    def show(name, item):
        low, high = item["ci95"]
        print(f"  {name:<28}{item['passed']:>4}/{item['total']:<4}"
              f"{item['rate']:>7.1%}  (95% CI {low:.0%}-{high:.0%})")

    show("CASES FULLY PASSED", summary["cases_fully_passed"])
    for title in ("by_check", "by_category"):
        print(title.replace("_", " "))
        for name, item in summary[title].items():
            show(name, item)
    if summary["first_draft_passed"]["total"]:
        show("WITHOUT ANSWER CHECKER", summary["first_draft_passed"])
        print(f"answer sources: {summary['sources']}")
    print(f"answers that assumed a currency: {summary['assumed_currency']}")
    print(f"errors: {summary['errors']}  median: {summary['seconds_median']}s"
          f"  p95: {summary['seconds_p95']}s")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=llm_service.MODEL_NAME)
    parser.add_argument("--split", choices=("all", "dev", "test"), default="all")
    parser.add_argument("--category", help="run only one category")
    parser.add_argument("--sample", type=int, help="run only N spread-out cases")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--rescore", type=Path, help="score a saved results file")
    parser.add_argument("--label", default="run", help="name used in the file")
    args = parser.parse_args()

    cases = json.loads(DATASET_PATH.read_text())["cases"]
    cases_by_id = {case["case_id"]: case for case in cases}

    if args.rescore:
        path = args.rescore
        output = json.loads(path.read_text())
    else:
        if args.category:
            cases = [case for case in cases if case["category"] == args.category]
        selected = select_cases(cases, args.split, args.sample)
        if not selected:
            parser.error("no cases match these options")
        print(f"Running {len(selected)} cases on {args.model}")
        now = datetime.now(timezone.utc)
        safe_model = args.model.replace(":", "-").replace("/", "-")
        path = RESULTS_DIR / f"{safe_model}-{args.label}-{now:%Y%m%dT%H%M%S}.json"
        path.parent.mkdir(exist_ok=True)
        partial = path.with_suffix(".partial.jsonl")
        started = time.perf_counter()
        records = asyncio.run(run_cases(selected, args.model, args.workers, partial))
        output = {
            "model": args.model, "split": args.split, "workers": args.workers,
            "run_at": now.isoformat(timespec="seconds"),
            "currency_in_evidence": True,
            "wall_seconds": round(time.perf_counter() - started, 1),
            "records": records,
        }

    score_records(
        output["records"], cases_by_id, output.get("currency_in_evidence", False)
    )
    output["summary"] = summarize(output["records"])
    output["summary_by_split"] = {
        split: summarize(records) for split in ("dev", "test")
        if (records := [r for r in output["records"] if r["split"] == split])
    }
    path.write_text(json.dumps(output, indent=2) + "\n")
    if not args.rescore:
        partial.unlink()
    print_summary(output["summary"])
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
