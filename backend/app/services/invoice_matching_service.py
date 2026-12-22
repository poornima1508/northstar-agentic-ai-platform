from contextlib import closing

from backend.app.finance_reader_database import get_finance_reader_connection
from backend.app.services.matching_engine import evaluate_invoice_line


def evaluate_invoice(invoice_id: str) -> dict:
    """Evaluate an invoice against purchase orders and posted receipts."""

    with closing(get_finance_reader_connection()) as conn, conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status, currency_code FROM supplier_invoices "
                "WHERE invoice_id = %s",
                (invoice_id,),
            )
            invoice_header = cur.fetchone()

            if invoice_header is None:
                raise ValueError(f"Invoice not found: {invoice_id}")

            erp_invoice_status, currency_code = invoice_header

            cur.execute("""
                SELECT
                    il.invoice_line_id,
                    pol.item_description,
                    pol.quantity_ordered,
                    COALESCE((
                        SELECT SUM(grl.quantity_received - grl.quantity_rejected)
                        FROM goods_receipt_lines grl
                        JOIN goods_receipts gr
                          ON gr.receipt_id = grl.receipt_id
                         AND gr.po_id = grl.po_id
                        WHERE grl.po_id = pol.po_id
                          AND grl.po_line_id = pol.po_line_id
                          AND gr.status = 'POSTED'
                    ), 0) AS received_quantity,
                    il.quantity_invoiced,
                    COALESCE((
                        SELECT SUM(other.quantity_invoiced)
                        FROM supplier_invoice_lines other
                        JOIN supplier_invoices si
                          ON si.invoice_id = other.invoice_id
                        WHERE other.po_id = pol.po_id
                          AND other.po_line_id = pol.po_line_id
                          AND other.invoice_id <> il.invoice_id
                          AND si.status <> 'CANCELLED'
                    ), 0) AS other_invoiced_quantity,
                    pol.unit_price AS po_unit_price,
                    il.unit_price AS invoice_unit_price
                FROM supplier_invoice_lines il
                JOIN purchase_order_lines pol
                  ON il.po_id = pol.po_id
                 AND il.po_line_id = pol.po_line_id
                WHERE il.invoice_id = %s
                ORDER BY il.line_number
            """, (invoice_id,))

            rows = cur.fetchall()

    if not rows:
        raise ValueError(f"No invoice lines found for {invoice_id}")

    results = []

    for row in rows:
        (
            invoice_line_id,
            item_description,
            po_quantity,
            received_quantity,
            invoiced_quantity,
            other_invoiced_quantity,
            po_unit_price,
            invoice_unit_price,
        ) = row

        match = evaluate_invoice_line(
            po_quantity=po_quantity,
            received_quantity=received_quantity,
            invoiced_quantity=invoiced_quantity,
            other_invoiced_quantity=other_invoiced_quantity,
            po_unit_price=po_unit_price,
            invoice_unit_price=invoice_unit_price,
        )

        results.append({
            "invoice_line_id": invoice_line_id,
            "item_description": item_description,
            "status": match["status"],
            "exceptions": match["exceptions"],
            "price_check": match["price_check"],
            "quantity_check": match["quantity_check"],
        })

    overall_status = (
        "BLOCKED"
        if any(line["status"] == "BLOCKED" for line in results)
        else "MATCHED"
    )

    return {
        "invoice_id": invoice_id,
        "erp_invoice_status": erp_invoice_status,
        "currency_code": currency_code,
        "evaluation_status": overall_status,
        "line_count": len(results),
        "lines": results,
    }
