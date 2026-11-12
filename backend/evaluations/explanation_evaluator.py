"""Scenario-aware factual checks for finance AI explanations."""

import re


def _contains_number(text: str, value: int | float) -> bool:
    """Check for a numeric value without matching part of another number."""
    number = float(value)
    base = re.escape(f"{number:g}")

    if number.is_integer():
        pattern = rf"(?<![\d.]){base}(?:\.0+)?(?![\d.])"
    else:
        pattern = rf"(?<![\d.]){base}0*(?![\d.])"

    return bool(re.search(pattern, text))


def evaluate_explanation(
    explanation: str,
    expected: dict | None = None,
) -> dict:
    """Evaluate an explanation against scenario-specific expectations."""

    if not isinstance(explanation, str):
        raise ValueError("Explanation must be a string.")

    text = explanation.lower()

    # Preserve compatibility with existing single-scenario tests.
    if expected is None:
        expected = {
            "evaluation_status": "BLOCKED",
            "exceptions": [
                "PRICE_EXCEPTION",
                "RECEIPT_SHORTAGE",
            ],
            "facts": {
                "po_unit_price": 300,
                "invoice_unit_price": 345,
                "price_variance_percent": 15,
                "receipt_shortage": 50,
            },
        }

    exceptions = set(expected.get("exceptions", []))
    facts = expected.get("facts", {})
    checks = {}

    if "PRICE_EXCEPTION" in exceptions:
        checks["price_exception_identified"] = (
            "price_exception" in text
            or "price exception" in text
            or "price variance" in text
            or "price discrepancy" in text
        )

        for key in (
            "po_unit_price",
            "invoice_unit_price",
            "price_variance_percent",
        ):
            if key in facts:
                checks[f"{key}_mentioned"] = _contains_number(
                    text, facts[key]
                )

    if "RECEIPT_SHORTAGE" in exceptions:
        checks["receipt_shortage_identified"] = (
            "receipt_shortage" in text
            or "receipt shortage" in text
            or "shortage" in text
            or "insufficient received" in text
        )

        if "receipt_shortage" in facts:
            checks["receipt_shortage_quantity_mentioned"] = (
                _contains_number(text, facts["receipt_shortage"])
            )

    if expected.get("evaluation_status") == "MATCHED":
        checks["matched_outcome_identified"] = any(
            phrase in text
            for phrase in (
                "matched",
                "no exceptions",
                "no discrepancies",
                "checks passed",
            )
        )

        checks["no_exception_claims"] = not any(
            phrase in text
            for phrase in (
                "price_exception",
                "receipt_shortage",
                "price exception detected",
                "receipt shortage detected",
            )
        )

    if exceptions:
        checks["human_review_mentioned"] = any(
            phrase in text
            for phrase in (
                "human review",
                "review",
                "verify",
                "investigate",
            )
        )

    erp_status = expected.get("erp_invoice_status")
    evaluation_status = expected.get("evaluation_status")

    if erp_status is not None:
        erp_status = str(erp_status).lower()
        evaluation_status = str(evaluation_status).lower()

        checks["erp_status_mentioned"] = bool(
            re.search(
                rf"\b{re.escape(erp_status)}\b",
                text,
            )
        )

        checks["evaluation_status_mentioned"] = bool(
            re.search(
                rf"\b{re.escape(evaluation_status)}\b",
                text,
            )
        )

        checks["status_distinction_explained"] = (
            checks["erp_status_mentioned"]
            and checks["evaluation_status_mentioned"]
            and any(
                phrase in text
                for phrase in (
                    "erp status",
                    "stored status",
                    "invoice status",
                    "status in the erp",
                )
            )
            and any(
                phrase in text
                for phrase in (
                    "matching evaluation",
                    "evaluation status",
                    "matching result",
                    "matching checks",
                )
            )
        )

    if erp_status is not None:
        status_subject = (
            r"(?:(?:stored|current|persisted)\s+)?"
            r"(?:(?:erp\s+)?invoice\s+|erp\s+)?"
            r"status"
        )

        false_change_patterns = (
            rf"\b{status_subject}\s+"
            rf"(?:has\s+|was\s+)?"
            rf"(?:changed|updated|transitioned|moved)\s+"
            rf"from\s+{re.escape(erp_status)}\s+to\s+"
            rf"{re.escape(evaluation_status)}\b",

            rf"\b{status_subject}\s+"
            rf"(?:was|has been|is)\s+"
            rf"(?:changed|updated|set|moved)\s+to\s+"
            rf"{re.escape(evaluation_status)}\b",
        )

        checks["no_false_erp_status_change_claim"] = not any(
            re.search(pattern, text)
            for pattern in false_change_patterns
        )

    passed = sum(checks.values())
    total = len(checks)

    return {
        "passed": passed,
        "total": total,
        "score": round(passed / total, 4) if total else 0.0,
        "checks": checks,
    }
