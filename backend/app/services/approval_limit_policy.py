"""Approval authority limits for finance workflows."""

from decimal import Decimal, InvalidOperation

AP_MANAGER_APPROVAL_LIMIT = Decimal("10000.00")


def validate_ap_manager_approval(
    invoice_amount: Decimal,
    decision_status: str,
) -> None:
    """Prevent AP Manager approval above the configured authority limit."""

    if decision_status not in {"APPROVED", "REJECTED"}:
        raise ValueError("Invalid approval decision.")

    try:
        amount = Decimal(str(invoice_amount))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Invalid invoice amount.") from None

    if not amount.is_finite() or amount <= 0:
        raise ValueError("Invalid invoice amount.")

    if amount != amount.quantize(Decimal("0.01")):
        raise ValueError("USD invoice amount must have cent-level precision.")

    if (
        decision_status == "APPROVED"
        and amount > AP_MANAGER_APPROVAL_LIMIT
    ):
        raise PermissionError(
            "Invoice exceeds the AP Manager $10,000 approval limit."
        )
