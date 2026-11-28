"""Scenario-aware factual checks for finance AI explanations."""

import re
from decimal import Decimal, InvalidOperation


def _contains_number(text: str, value: int | float) -> bool:
    """Find numeric values without confusing punctuation and decimals."""
    try:
        expected = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return False

    pattern = (
        r"(?<![\w.])"
        r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)"
        r"(?:\.\d+)?"
        r"(?![\w]|\.\d)"
    )

    for match in re.finditer(pattern, text):
        try:
            actual = Decimal(match.group().replace(",", ""))
            if actual == expected:
                return True
        except InvalidOperation:
            continue

    return False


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

        if "price_difference" in facts:
            amount_pattern = (
                r"([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)"
                r"(?:\.\d+)?)"
            )

            difference_patterns = (
                r"\b(?:unit\s+)?price\s+difference\s+"
                r"(?:is|of|:|=)\s*\$?\s*" + amount_pattern + r"\b",

                r"(?<![\w.])\$?\s*" + amount_pattern
                + r"\s+(?:unit\s+)?overcharge\b",

                r"\bovercharge\s+(?:is|of|:|=)\s*\$?\s*"
                + amount_pattern + r"\b",
            )

            difference_matches = [
                value
                for pattern in difference_patterns
                for value in re.findall(pattern, text)
            ]

            try:
                expected_difference = Decimal(str(facts["price_difference"]))
                stated_differences = [
                    Decimal(value.replace(",", ""))
                    for value in difference_matches
                ]
                checks["price_difference_accurate"] = (
                    bool(stated_differences)
                    and all(
                        value == expected_difference
                        for value in stated_differences
                    )
                )
            except (InvalidOperation, TypeError, ValueError):
                checks["price_difference_accurate"] = False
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

        if "receipt_shortage" in facts:
            shortage_matches = re.findall(
                r"\b(?:receipt\s+shortage|shortage\s+quantity)"
                r"\s*(?:is|of|:|=)\s*"
                r"([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)"
                r"(?:\.\d+)?)\b",
                text,
            )

            try:
                expected_shortage = Decimal(str(facts["receipt_shortage"]))
                stated_shortages = [
                    Decimal(value.replace(",", ""))
                    for value in shortage_matches
                ]
                checks["receipt_shortage_accurate"] = (
                    bool(stated_shortages)
                    and all(
                        value == expected_shortage
                        for value in stated_shortages
                    )
                )
            except (InvalidOperation, TypeError, ValueError):
                checks["receipt_shortage_accurate"] = False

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

        status_sentences = re.split(r"[.!?]+", text)

        erp_status_claims = []
        evaluation_status_claims = []

        for sentence in status_sentences:
            sentence = sentence.strip()

            if not sentence:
                continue

            if re.search(
                r"\b(?:erp invoice|erp status|stored status|invoice status)\b",
                sentence,
            ):
                erp_status_claims.append(sentence)

            if re.search(
                r"\b(?:matching evaluation|evaluation status|matching result)\b",
                sentence,
            ):
                evaluation_status_claims.append(sentence)

        known_statuses = {
            "DRAFT",
            "BLOCKED",
            "MATCHED",
            "APPROVED",
            "PAID",
            "CANCELLED",
        }

        def claims_match_expected(sentences, expected_status):
            if not sentences:
                return False

            expected_status = expected_status.upper()

            for sentence in sentences:
                mentioned = {
                    status
                    for status in known_statuses
                    if re.search(
                        rf"\b{re.escape(status)}\b",
                        sentence,
                        re.IGNORECASE,
                    )
                }

                if mentioned and expected_status not in mentioned:
                    return False

                for status in mentioned - {expected_status}:
                    status_pattern = (
                        rf"\b{re.escape(status)}\b"
                    )

                    for match in re.finditer(
                        status_pattern,
                        sentence,
                        re.IGNORECASE,
                    ):
                        prefix = sentence[:match.start()].rstrip()

                        negated = bool(
                            re.search(
                                r"\b(?:not|never|neither|nor)\s+$",
                                prefix,
                            )
                        )

                        if not negated:
                            return False

            return True

        status_associations_valid = (
            claims_match_expected(erp_status_claims, erp_status)
            and claims_match_expected(
                evaluation_status_claims, evaluation_status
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
                    "erp invoice remains",
                    "erp invoice is",
                    "erp invoice stays",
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
            and status_associations_valid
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
