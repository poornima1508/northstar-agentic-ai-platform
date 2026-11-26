"""Read-only financial authorization preflight checks."""

from backend.app.security.financial_authorization import (
    validate_financial_authorization,
)
from backend.app.services.invoice_financial_service import (
    get_invoice_financial_details,
)


def check_invoice_financial_authorization(
    invoice_id: str,
    actor_role: str,
) -> dict:
    """Validate authorization without recording or executing a decision."""

    details = get_invoice_financial_details(invoice_id)

    validate_financial_authorization(
        actor_role=actor_role,
        invoice_amount=details["total_amount"],
        currency_code=details["currency_code"],
    )

    return {
        "invoice_id": details["invoice_id"],
        "authorized_amount": details["total_amount"],
        "currency_code": details["currency_code"],
        "policy_check_passed": True,
    }
