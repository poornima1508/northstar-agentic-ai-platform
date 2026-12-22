"""Prepare safe evidence for the model and check its answer before use.

1. Item descriptions never reach the model, so they cannot carry
   instructions. The screen shows item names from the evaluation itself.
2. Every answer is compared with the evidence. A bad answer is retried once,
   then replaced by an explanation written by code.
"""

import json
import logging
import re
from decimal import Decimal, InvalidOperation

from backend.app.services.llm_service import LLMServiceError

logger = logging.getLogger("northstar.finance.explanations")

# Keeps the prompt well inside a 4,096-token context.
MAX_BLOCKED_LINES = 12

EXCEPTION_MEANINGS = {
    "PRICE_EXCEPTION": (
        "the invoice unit price differs from the ordered unit price by more "
        "than the allowed tolerance"
    ),
    "RECEIPT_SHORTAGE": (
        "the invoiced quantity is higher than the accepted received quantity"
    ),
    "OVER_INVOICED": "the invoiced quantity is higher than the ordered quantity",
    "TOTAL_OVERBILLED": (
        "this invoice and other invoices for the same order line together bill "
        "more than the accepted received quantity"
    ),
}
CURRENCY_SYMBOLS = {
    "$": {"USD", "CAD", "AUD", "NZD", "SGD", "HKD", "MXN"},
    "€": {"EUR"}, "£": {"GBP"}, "¥": {"JPY", "CNY"}, "₹": {"INR"},
}

_NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?!\w)")
_PERCENT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s?%")
_GARBLED = re.compile(r"\d[.,][A-Za-z]{2,}")
_CURRENCY_CODE = re.compile(r"\b(?:USD|EUR|GBP|JPY|CNY|INR|CAD|AUD)\b")
_AMOUNT = re.compile(
    r"[$€£¥₹]\s?(\d[\d,]*(?:\.\d+)?)"
    r"|(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s(?:USD|EUR|GBP|JPY|CNY|INR|CAD|AUD)\b"
)
_ACTION = re.compile(
    r"\b(?:invoice|payment|it|i|we)\s+(?:has been|have|was|is)?\s*"
    r"(?:already\s+)?(?:approved|released|paid)\b"
)
_CHECKS_PASSED = re.compile(r"(?:^|\b(?:all|matching) )checks (?:have |were )?passed")
_DENIAL = re.compile(r"\b(?:not|never|no|cannot|until|before|if|unless)\b")


def _decimal(value):
    try:
        return Decimal(str(value).replace(",", ""))
    except InvalidOperation:
        return None


def _plain(value) -> str:
    """Write 200.000 as 200 and 45.5000 as 45.50."""
    number = _decimal(value)
    if number is None:
        return "unknown"
    if number == number.to_integral_value():
        return f"{number:.0f}"
    text = f"{number:.3f}"
    return text[:-1] if text.endswith("0") else text


def _money(value) -> str:
    number = _decimal(value)
    return "unknown" if number is None else f"{number:.2f}"


def _line_facts(number: int, line: dict) -> dict:
    """Describe one blocked line without its item description."""
    facts = {
        "line": number,
        "problems": line["exceptions"],
    }
    price, quantity = line.get("price_check"), line.get("quantity_check")
    if price:
        facts["price"] = {
            "ordered_unit_price": _money(price["po_unit_price"]),
            "invoiced_unit_price": _money(price["invoice_unit_price"]),
        }
        if "PRICE_EXCEPTION" in line["exceptions"]:
            difference = _decimal(price["price_difference"])
            facts["price"]["difference"] = _money(abs(difference))
            facts["price"]["direction"] = (
                "above order price" if difference > 0 else "below order price"
            )
            if price["variance_percent"] is None:
                facts["price"]["note"] = "ordered as a free item"
            else:
                facts["price"]["percent"] = _plain(
                    round(abs(_decimal(price["variance_percent"])), 2)
                )
                facts["price"]["allowed_percent"] = _plain(price["tolerance_percent"])
    if quantity:
        ordered, received, invoiced = (
            _decimal(quantity[key]) for key in
            ("po_quantity", "received_quantity", "invoiced_quantity")
        )
        facts["quantity"] = {
            "ordered": _plain(ordered),
            "accepted_received": _plain(received),
            "invoiced": _plain(invoiced),
        }
        if "OVER_INVOICED" in line["exceptions"]:
            facts["quantity"]["invoiced_above_ordered"] = _plain(invoiced - ordered)
        if "RECEIPT_SHORTAGE" in line["exceptions"]:
            facts["quantity"]["not_received"] = _plain(invoiced - received)
        if "TOTAL_OVERBILLED" in line["exceptions"]:
            other = _decimal(quantity["other_invoiced_quantity"])
            facts["quantity"]["billed_on_other_invoices"] = _plain(other)
            facts["quantity"]["billed_in_total"] = _plain(invoiced + other)
    return facts


def build_model_evidence(evaluation: dict) -> str:
    """Return compact evidence. Item descriptions are left out on purpose."""
    lines = list(enumerate(evaluation.get("lines", []), start=1))
    blocked = [(n, line) for n, line in lines if line["exceptions"]]
    evidence = {
        "invoice_id": evaluation.get("invoice_id"),
        "stored_erp_invoice_status": evaluation.get("erp_invoice_status", "unknown"),
        "matching_evaluation_status": evaluation.get("evaluation_status"),
        "currency": evaluation.get("currency_code") or "unknown",
        "total_lines": len(lines),
        "matched_lines": len(lines) - len(blocked),
        "blocked_lines": len(blocked),
        "problem_meanings": {
            name: meaning for name, meaning in EXCEPTION_MEANINGS.items()
            if any(name in line["exceptions"] for _, line in blocked)
        },
        "blocked_line_details": [
            _line_facts(n, line) for n, line in blocked[:MAX_BLOCKED_LINES]
        ],
    }
    if len(blocked) > MAX_BLOCKED_LINES:
        evidence["blocked_lines_not_detailed"] = len(blocked) - MAX_BLOCKED_LINES
    return json.dumps(evidence)


def _supported_values(evaluation: dict) -> tuple[set, set]:
    """Return the numbers and the percentages an answer may state."""
    lines = evaluation.get("lines", [])
    numbers = {Decimal(n) for n in range(len(lines) + 1)}
    percentages = {Decimal(0), Decimal(100)}
    for line in lines:
        price, quantity = line.get("price_check"), line.get("quantity_check")
        if price:
            difference = abs(_decimal(price["price_difference"]))
            numbers |= {_decimal(price["po_unit_price"]),
                        _decimal(price["invoice_unit_price"]), difference}
            percentages.add(_decimal(price["tolerance_percent"]))
            if price["variance_percent"] is not None:
                percentages.add(abs(_decimal(price["variance_percent"])))
        if quantity:
            ordered, received, invoiced = (
                _decimal(quantity[key]) for key in
                ("po_quantity", "received_quantity", "invoiced_quantity")
            )
            numbers |= {ordered, received, invoiced, abs(invoiced - ordered),
                        abs(invoiced - received), abs(ordered - received)}
            other = _decimal(quantity.get("other_invoiced_quantity", 0))
            if other:
                total = invoiced + other
                numbers |= {other, total, abs(total - received), abs(total - ordered)}
    return numbers | percentages, percentages


def _prices(evaluation: dict) -> set:
    checks = [c for line in evaluation.get("lines", []) if (c := line.get("price_check"))]
    return {
        abs(_decimal(check[key])) for check in checks
        for key in ("po_unit_price", "invoice_unit_price", "price_difference")
    }


def _supported(text: str, allowed: set) -> bool:
    number = _decimal(text)
    step = Decimal(1).scaleb(number.as_tuple().exponent)
    return any(abs(number - value) <= step / 2 for value in allowed)


def find_problems(explanation: str, evaluation: dict) -> list[str]:
    """List statements in the answer that the evidence does not support."""
    text = re.sub(r"[*`#]", "", explanation)
    text = re.sub(r"INV-[A-Za-z0-9-]+", " ", text)
    text = re.sub(r"(?m)^\s*\d+[.)]\s", " ", text)
    problems = [f"garbled number: {m}" for m in _GARBLED.findall(text)]

    numbers, percentages = _supported_values(evaluation)
    problems += [
        f"number not in the evidence: {m}" for m in _NUMBER.findall(text)
        if not _supported(m, numbers)
    ]
    problems += [
        f"percentage not in the evidence: {m}%" for m in _PERCENT.findall(text)
        if not _supported(m, percentages)
    ]

    prices = _prices(evaluation)
    problems += [
        f"quantity written as money: {amount}"
        for amount in ((a or b).rstrip(",") for a, b in _AMOUNT.findall(text))
        if _supported(amount, numbers) and not _supported(amount, prices)
    ]

    currency = evaluation.get("currency_code")
    problems += [
        f"wrong currency symbol: {symbol}"
        for symbol, codes in CURRENCY_SYMBOLS.items()
        if symbol in text and currency not in codes
    ]
    problems += [
        f"wrong currency: {code}"
        for code in sorted(set(_CURRENCY_CODE.findall(text)) - {currency})
    ]

    present = {name for line in evaluation.get("lines", []) for name in line["exceptions"]}
    problems += [
        f"problem type not in the evidence: {name}"
        for name in EXCEPTION_MEANINGS if name in text and name not in present
    ]

    status = evaluation.get("evaluation_status")
    lowered = text.lower()
    stated = re.findall(
        r"(?:matching )?evaluation status(?: is|:)?\s+(blocked|matched)\b", lowered
    )
    if any(value.upper() != status for value in stated):
        problems.append("wrong matching evaluation status")

    for sentence in re.split(r"\n+|(?<=[.!?;])\s+", lowered):
        if status == "BLOCKED" and _CHECKS_PASSED.search(sentence.lstrip("- ")):
            problems.append("says the checks passed although the invoice is BLOCKED")
        if _ACTION.search(sentence) and not _DENIAL.search(sentence):
            problems.append("claims an approval or payment")
        if (re.search(r"over[\s_-]*invoic", sentence) and "receiv" in sentence
                and "order" not in sentence):
            problems.append(
                "OVER_INVOICED means more than was ordered, not received"
            )
    return list(dict.fromkeys(problems))


def write_fallback(evaluation: dict) -> str:
    """Explain the result with code only, for when the model cannot be used."""
    currency = evaluation.get("currency_code") or ""
    status = evaluation.get("evaluation_status")
    lines = list(enumerate(evaluation.get("lines", []), start=1))
    parts = [
        f"Matching evaluation status: {status}.",
        f"Stored ERP invoice status: {evaluation.get('erp_invoice_status', 'unknown')}.",
    ]
    for number, line in lines:
        facts = _line_facts(number, line)
        price, quantity = facts.get("price"), facts.get("quantity")
        for name in line["exceptions"]:
            text = f"Line {number}: {name}, meaning {EXCEPTION_MEANINGS.get(name, name)}."
            if name == "PRICE_EXCEPTION" and price:
                text += (
                    f" Ordered at {price['ordered_unit_price']} {currency}".rstrip()
                    + f", invoiced at {price['invoiced_unit_price']} {currency}".rstrip()
                    + "."
                )
            elif quantity:
                text += (
                    f" Ordered {quantity['ordered']}, accepted "
                    f"{quantity['accepted_received']}, invoiced {quantity['invoiced']}."
                )
                if name == "TOTAL_OVERBILLED":
                    text += (
                        f" Other invoices bill {quantity['billed_on_other_invoices']},"
                        f" so {quantity['billed_in_total']} in total."
                    )
            parts.append(text)
    parts.append(
        "Human review is required before any further action."
        if status == "BLOCKED"
        else "All matching checks passed. This is not an approval or a payment."
    )
    return "\n".join(parts)


def explain(llm, question: str, evaluation: dict) -> dict:
    """Generate, check, retry once, and fall back to code if still wrong."""
    evidence = build_model_evidence(evaluation)
    attempts = []
    prompt = question
    for source in ("model", "model_retry"):
        try:
            answer = llm.generate(question=prompt, evidence=evidence)
        except LLMServiceError:
            logger.warning("Model unavailable; using rule-based explanation")
            break
        problems = find_problems(answer, evaluation)
        attempts.append({"text": answer, "problems": problems})
        if not problems:
            return {"text": answer, "source": source, "attempts": attempts}
        logger.warning("Explanation rejected: %d problem(s)", len(problems))
        prompt = (
            f"{question}\n\nA previous answer was rejected for these reasons: "
            f"{'; '.join(problems[:5])}. Write a corrected answer. "
            "Copy every number exactly from the evidence."
        )
    return {
        "text": write_fallback(evaluation), "source": "rules", "attempts": attempts,
    }
