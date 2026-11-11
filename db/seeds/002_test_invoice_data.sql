BEGIN;

INSERT INTO supplier_invoices (
    invoice_id,
    supplier_id,
    po_id,
    supplier_invoice_number,
    invoice_date,
    due_date,
    currency_code,
    total_amount,
    status
)
VALUES (
    'INV-10482',
    'SUP-0001',
    'PO-20841',
    'MWIS-2026-10482',
    '2026-11-10',
    '2026-12-10',
    'USD',
    54500.00,
    'DRAFT'
)
ON CONFLICT (invoice_id) DO NOTHING;

INSERT INTO supplier_invoice_lines (
    invoice_line_id,
    invoice_id,
    po_id,
    po_line_id,
    line_number,
    quantity_invoiced,
    unit_price
)
VALUES
(
    'INVL-10482-01',
    'INV-10482',
    'PO-20841',
    'POL-20841-01',
    1,
    100,
    345.00
),
(
    'INVL-10482-02',
    'INV-10482',
    'PO-20841',
    'POL-20841-02',
    2,
    200,
    100.00
)
ON CONFLICT (invoice_line_id) DO NOTHING;

COMMIT;
