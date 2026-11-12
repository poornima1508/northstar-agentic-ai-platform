"""Read-only tools for enterprise finance investigations."""

import re

from backend.app.services.invoice_matching_service import evaluate_invoice


INVOICE_ID_PATTERN = re.compile(r"^INV-[A-Za-z0-9-]{1,40}$")


def get_invoice_evaluation(invoice_id: str) -> dict:
    """Retrieve deterministic invoice matching evidence."""

    if not isinstance(invoice_id, str):
        raise ValueError("Invoice ID must be a string.")

    invoice_id = invoice_id.strip()

    if not INVOICE_ID_PATTERN.fullmatch(invoice_id):
        raise ValueError(
            "Invalid invoice ID. Expected format: INV- followed "
            "by letters, numbers, or hyphens."
        )

    evaluation = evaluate_invoice(invoice_id)

    return {
        "tool_name": "get_invoice_evaluation",
        "invoice_id": invoice_id,
        "evaluation": evaluation,
        "read_only": True,
    }
