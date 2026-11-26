"""Financial authorization policy for Northstar Finance Intelligence."""

from decimal import Decimal, InvalidOperation

from backend.app.security.rbac import Permission, has_permission


AP_MANAGER_LIMIT_USD = Decimal("10000.00")


def validate_financial_authorization(
    actor_role: str,
    invoice_amount: Decimal,
    currency_code: str,
) -> None:
    """Fail closed unless the actor and invoice satisfy the policy."""

    if not has_permission(
        actor_role,
        Permission.AUTHORIZE_FINANCIAL_ACTION,
    ):
        raise PermissionError(
            "Actor lacks financial authorization permission."
        )

    if not isinstance(currency_code, str) or currency_code.strip() != "USD":
        raise PermissionError(
            "Financial authorization requires USD currency."
        )

    if isinstance(invoice_amount, bool) or not isinstance(
        invoice_amount, (Decimal, int, str)
    ):
        raise PermissionError("Invalid invoice amount.")

    try:
        amount = Decimal(invoice_amount)
    except (InvalidOperation, ValueError, TypeError):
        raise PermissionError("Invalid invoice amount.") from None

    if not amount.is_finite() or amount <= 0:
        raise PermissionError("Invoice amount must be positive and finite.")

    if amount.as_tuple().exponent < -2:
        if any(
            digit != 0
            for digit in amount.as_tuple().digits[
                amount.as_tuple().exponent + 2:
            ]
        ):
            raise PermissionError(
                "USD invoice amount must have cent-level precision."
            )

    if amount > AP_MANAGER_LIMIT_USD:
        raise PermissionError(
            "Invoice exceeds the AP Manager's $10,000 authorization limit."
        )
