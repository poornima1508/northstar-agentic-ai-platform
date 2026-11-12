-- FIN-EVAL-002: Fully matched synthetic invoice.
-- Creates a purchase order, posted receipt, and matching invoice.
-- Preserves all existing financial records.

BEGIN;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM public.purchase_orders
        WHERE po_id = 'PO-20842'
    ) OR EXISTS (
        SELECT 1 FROM public.supplier_invoices
        WHERE invoice_id = 'INV-10483'
    ) OR EXISTS (
        SELECT 1 FROM public.goods_receipts
        WHERE receipt_id = 'GR-30002'
    ) THEN
        RAISE EXCEPTION
            'Scenario IDs already exist. No records inserted.';
    END IF;
END
$$;

INSERT INTO public.purchase_orders (
    po_id, supplier_id, order_date,
    expected_delivery_date, currency_code,
    total_amount, status
)
VALUES (
    'PO-20842', 'SUP-0002', '2026-11-10',
    '2026-11-20', 'USD', 2500.00, 'APPROVED'
);

INSERT INTO public.purchase_order_lines (
    po_line_id, po_id, line_number,
    item_code, item_description,
    quantity_ordered, unit_of_measure, unit_price
)
VALUES (
    'POL-20842-01', 'PO-20842', 1,
    'FASTENER-001', 'Industrial Fasteners',
    100, 'PCS', 25.00
);

INSERT INTO public.goods_receipts (
    receipt_id, po_id, receipt_date,
    warehouse_code, received_by, status
)
VALUES (
    'GR-30002', 'PO-20842', '2026-11-11',
    'WH-CHI-01', 'EMP-1001', 'POSTED'
);

INSERT INTO public.goods_receipt_lines (
    receipt_line_id, receipt_id, po_id,
    po_line_id, quantity_received, quantity_rejected
)
VALUES (
    'GRL-30002-01', 'GR-30002', 'PO-20842',
    'POL-20842-01', 100, 0
);

INSERT INTO public.supplier_invoices (
    invoice_id, supplier_id, po_id,
    supplier_invoice_number, invoice_date,
    due_date, currency_code, total_amount, status
)
VALUES (
    'INV-10483', 'SUP-0002', 'PO-20842',
    'GLC-2026-10483', '2026-11-11',
    '2026-12-26', 'USD', 2500.00, 'DRAFT'
);

INSERT INTO public.supplier_invoice_lines (
    invoice_line_id, invoice_id, po_id,
    po_line_id, line_number,
    quantity_invoiced, unit_price
)
VALUES (
    'INVL-10483-01', 'INV-10483', 'PO-20842',
    'POL-20842-01', 1, 100, 25.00
);

COMMIT;
