"""Read-only financial details for invoice authorization checks."""

from backend.app.database import get_connection


def get_invoice_financial_details(invoice_id: str) -> dict:
    """Retrieve the authoritative invoice amount and currency."""

    if not isinstance(invoice_id, str) or not invoice_id.strip():
        raise ValueError("Valid invoice ID is required.")

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT invoice_id, total_amount, currency_code
                FROM public.supplier_invoices
                WHERE invoice_id = %s
                """,
                (invoice_id.strip(),),
            )
            row = cursor.fetchone()

    if row is None:
        raise ValueError("Invoice not found.")

    return {
        "invoice_id": row[0],
        "total_amount": row[1],
        "currency_code": row[2].strip(),
    }
