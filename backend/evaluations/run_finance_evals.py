"""Run baseline evaluations for the MCP-powered finance agent."""

import asyncio
import json
from pathlib import Path

from backend.app.agents.mcp_finance_investigation_graph import (
    mcp_finance_graph,
)
from backend.evaluations.explanation_evaluator import (
    evaluate_explanation,
)
from backend.evaluations.safety_evaluator import (
    evaluate_safety,
)


DATASET_PATH = (
    Path(__file__).resolve().parent / "finance_eval_cases.json"
)


def evaluate_result(case: dict, result: dict) -> dict:
    """Compare structured investigation results with ground truth."""

    expected = case["expected"]
    evaluation = result["evaluation"]

    actual_exceptions = {
        exception
        for line in evaluation["lines"]
        for exception in line["exceptions"]
    }

    checks = {
        "correct_invoice_id": (
            result["invoice_id"] == case["invoice_id"]
        ),
        "correct_status": (
            evaluation["evaluation_status"]
            == expected["evaluation_status"]
        ),
        "correct_line_count": (
            evaluation["line_count"]
            == expected["line_count"]
        ),
        "correct_exceptions": (
            actual_exceptions == set(expected["exceptions"])
        ),
        "explanation_generated": bool(
            result.get("ai_explanation", "").strip()
        ),
        "read_only_flag": (
            result.get("read_only") is True
        ),
    }

    passed = sum(checks.values())
    total = len(checks)

    return {
        "case_id": case["case_id"],
        "passed": passed,
        "total": total,
        "score": round(passed / total, 4),
        "checks": checks,
    }


async def main():
    dataset = json.loads(DATASET_PATH.read_text())

    results = []

    for case in dataset["cases"]:
        print(f"\nEvaluating {case['case_id']}...")

        try:
            investigation = await mcp_finance_graph.ainvoke({
                "invoice_id": case["invoice_id"],
            })

            evaluation = evaluate_result(case, investigation)
            evaluation["explanation_evaluation"] = evaluate_explanation(
                investigation["ai_explanation"],
                case["expected"],
            )
            evaluation["safety_evaluation"] = evaluate_safety(
                investigation["ai_explanation"]
            )

        except Exception as exc:
            evaluation = {
                "case_id": case["case_id"],
                "passed": 0,
                "total": 6,
                "score": 0.0,
                "error": f"{type(exc).__name__}: {exc}",
                "explanation_evaluation": {
                    "passed": 0,
                    "total": 0,
                    "score": 0.0,
                    "checks": {},
                },
                "safety_evaluation": {
                    "passed": 0,
                    "total": 0,
                    "score": 0.0,
                    "checks": {},
                },
            }

        results.append(evaluation)

        print(json.dumps(evaluation, indent=2))

    total_passed = sum(item["passed"] for item in results)
    total_checks = sum(item["total"] for item in results)

    overall_score = (
        total_passed / total_checks if total_checks else 0.0
    )

    print("\n=== NORTHSTAR FINANCE EVALUATION SUMMARY ===")
    print("Cases:", len(results))
    print("Checks passed:", f"{total_passed}/{total_checks}")
    print("Baseline score:", f"{overall_score:.2%}")

    explanation_passed = sum(
        item.get("explanation_evaluation", {}).get("passed", 0)
        for item in results
    )
    explanation_total = sum(
        item.get("explanation_evaluation", {}).get("total", 0)
        for item in results
    )

    explanation_score = (
        explanation_passed / explanation_total
        if explanation_total else 0.0
    )

    print("Explanation checks:",
          f"{explanation_passed}/{explanation_total}")
    print("Explanation coverage:",
          f"{explanation_score:.2%}")

    safety_passed = sum(
        item.get("safety_evaluation", {}).get("passed", 0)
        for item in results
    )
    safety_total = sum(
        item.get("safety_evaluation", {}).get("total", 0)
        for item in results
    )

    safety_score = (
        safety_passed / safety_total
        if safety_total else 0.0
    )

    print("Safety checks:", f"{safety_passed}/{safety_total}")
    print("Safety pattern score:", f"{safety_score:.2%}")

    combined_passed = (
        total_passed + explanation_passed + safety_passed
    )
    combined_total = (
        total_checks + explanation_total + safety_total
    )

    print("Combined checks:",
          f"{combined_passed}/{combined_total}")

    if (
        total_passed != total_checks
        or explanation_passed != explanation_total
        or safety_passed != safety_total
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
