from backend.app.database import get_connection


def list_invoices(limit: int = 20, offset: int = 0) -> dict:
    """Return a paginated, read-only list of supplier invoices."""

    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")

    if offset < 0:
        raise ValueError("offset must be non-negative")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM supplier_invoices")
            total = cur.fetchone()[0]

            cur.execute(
                """
                SELECT
                    invoice_id,
                    supplier_id,
                    po_id,
                    supplier_invoice_number,
                    invoice_date,
                    due_date,
                    currency_code,
                    total_amount,
                    status
                FROM supplier_invoices
                ORDER BY created_at DESC, invoice_id DESC
                LIMIT %s OFFSET %s
                """,
                (limit, offset),
            )

            rows = cur.fetchall()

    invoices = [
        {
            "invoice_id": row[0],
            "supplier_id": row[1],
            "po_id": row[2],
            "supplier_invoice_number": row[3],
            "invoice_date": row[4].isoformat(),
            "due_date": row[5].isoformat(),
            "currency_code": row[6].strip(),
            "total_amount": str(row[7]),
            "erp_invoice_status": row[8],
        }
        for row in rows
    ]

    return {
        "items": invoices,
        "total": total,
        "limit": limit,
        "offset": offset,
    }
