\set ON_ERROR_STOP on

BEGIN;

-- Restrict fixture execution to the isolated Northstar test database.
DO $$
BEGIN
    IF current_database() <> 'northstar_finance_test'
       OR session_user <> 'northstar_isolated_admin' THEN
        RAISE EXCEPTION
            'Fixture requires the isolated Northstar test database and administrator';
    END IF;
END
$$;

-- Supplier
INSERT INTO public.suppliers (
    supplier_id, supplier_name, country_code,
    currency_code, payment_terms, status
)
VALUES (
    'SUP-LIVE-TEST-001', 'Northstar Synthetic Test Supplier',
    'US', 'USD', 'NET30', 'ACTIVE'
)
ON CONFLICT (supplier_id) DO NOTHING;

-- Purchase order
INSERT INTO public.purchase_orders (
    po_id, supplier_id, order_date, expected_delivery_date,
    currency_code, total_amount, status
)
VALUES (
    'PO-LIVE-TEST-001', 'SUP-LIVE-TEST-001',
    '2026-11-01', '2026-11-15',
    'USD', 20000.00, 'APPROVED'
)
ON CONFLICT (po_id) DO NOTHING;

-- Purchase order lines
INSERT INTO public.purchase_order_lines (
    po_line_id, po_id, line_number, item_code,
    item_description, quantity_ordered,
    unit_of_measure, unit_price
)
VALUES
    ('POL-LIVE-TEST-001', 'PO-LIVE-TEST-001', 1,
     'SENSOR-001', 'Industrial Sensor', 100, 'PCS', 100.00),
    ('POL-LIVE-TEST-002', 'PO-LIVE-TEST-001', 2,
     'MODULE-001', 'Control Module', 50, 'PCS', 200.00)
ON CONFLICT (po_line_id) DO NOTHING;

-- Posted goods receipt
INSERT INTO public.goods_receipts (
    receipt_id, po_id, receipt_date,
    warehouse_code, received_by, status
)
VALUES (
    'GR-LIVE-TEST-001', 'PO-LIVE-TEST-001',
    '2026-11-16', 'WH-TEST-001',
    'Synthetic Test Receiver', 'POSTED'
)
ON CONFLICT (receipt_id) DO NOTHING;

-- Goods receipt lines
INSERT INTO public.goods_receipt_lines (
    receipt_line_id, receipt_id, po_id,
    po_line_id, quantity_received, quantity_rejected
)
VALUES
    ('GRL-LIVE-TEST-001', 'GR-LIVE-TEST-001',
     'PO-LIVE-TEST-001', 'POL-LIVE-TEST-001', 100, 0),
    ('GRL-LIVE-TEST-002', 'GR-LIVE-TEST-001',
     'PO-LIVE-TEST-001', 'POL-LIVE-TEST-002', 30, 0)
ON CONFLICT (receipt_line_id) DO NOTHING;

-- Submitted invoice
INSERT INTO public.supplier_invoices (
    invoice_id, supplier_id, po_id,
    supplier_invoice_number, invoice_date, due_date,
    currency_code, total_amount, status
)
VALUES (
    'INV-10482', 'SUP-LIVE-TEST-001', 'PO-LIVE-TEST-001',
    'SYNTH-INV-10482', '2026-11-17', '2026-12-17',
    'USD', 21000.00, 'SUBMITTED'
)
ON CONFLICT (invoice_id) DO NOTHING;

-- Invoice lines: price exception and receipt shortage
INSERT INTO public.supplier_invoice_lines (
    invoice_line_id, invoice_id, po_id,
    po_line_id, line_number, quantity_invoiced, unit_price
)
VALUES
    ('IL-LIVE-TEST-001', 'INV-10482', 'PO-LIVE-TEST-001',
     'POL-LIVE-TEST-001', 1, 100, 110.00),
    ('IL-LIVE-TEST-002', 'INV-10482', 'PO-LIVE-TEST-001',
     'POL-LIVE-TEST-002', 2, 50, 200.00)
ON CONFLICT (invoice_line_id) DO NOTHING;

-- Validate existing supplier and purchase order data.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.suppliers
        WHERE supplier_id = 'SUP-LIVE-TEST-001'
          AND supplier_name = 'Northstar Synthetic Test Supplier'
          AND country_code = 'US'
          AND currency_code = 'USD'
          AND payment_terms = 'NET30'
          AND status = 'ACTIVE'
    ) THEN
        RAISE EXCEPTION 'Live fixture supplier mismatch';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM public.purchase_orders
        WHERE po_id = 'PO-LIVE-TEST-001'
          AND supplier_id = 'SUP-LIVE-TEST-001'
          AND order_date = DATE '2026-11-01'
          AND expected_delivery_date = DATE '2026-11-15'
          AND currency_code = 'USD'
          AND total_amount = 20000
          AND status = 'APPROVED'
    ) THEN
        RAISE EXCEPTION 'Live fixture purchase order mismatch';
    END IF;
END
$$;

-- Validate purchase order line data.
DO $$
BEGIN
    IF (
        SELECT COUNT(*)
        FROM public.purchase_order_lines
        WHERE po_id = 'PO-LIVE-TEST-001'
    ) <> 2 THEN
        RAISE EXCEPTION 'Live fixture purchase order line count mismatch';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM public.purchase_order_lines
        WHERE po_line_id = 'POL-LIVE-TEST-001'
          AND po_id = 'PO-LIVE-TEST-001'
          AND line_number = 1
          AND item_code = 'SENSOR-001'
          AND item_description = 'Industrial Sensor'
          AND quantity_ordered = 100
          AND unit_of_measure = 'PCS'
          AND unit_price = 100
          AND line_total = 10000
    ) THEN
        RAISE EXCEPTION 'Live fixture purchase order line 1 mismatch';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM public.purchase_order_lines
        WHERE po_line_id = 'POL-LIVE-TEST-002'
          AND po_id = 'PO-LIVE-TEST-001'
          AND line_number = 2
          AND item_code = 'MODULE-001'
          AND item_description = 'Control Module'
          AND quantity_ordered = 50
          AND unit_of_measure = 'PCS'
          AND unit_price = 200
          AND line_total = 10000
    ) THEN
        RAISE EXCEPTION 'Live fixture purchase order line 2 mismatch';
    END IF;
END
$$;

-- Validate posted goods receipt and its lines.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.goods_receipts
        WHERE receipt_id = 'GR-LIVE-TEST-001'
          AND po_id = 'PO-LIVE-TEST-001'
          AND receipt_date = DATE '2026-11-16'
          AND warehouse_code = 'WH-TEST-001'
          AND received_by = 'Synthetic Test Receiver'
          AND status = 'POSTED'
    ) THEN
        RAISE EXCEPTION 'Live fixture goods receipt mismatch';
    END IF;

    IF (
        SELECT COUNT(*)
        FROM public.goods_receipt_lines
        WHERE receipt_id = 'GR-LIVE-TEST-001'
    ) <> 2 THEN
        RAISE EXCEPTION 'Live fixture goods receipt line count mismatch';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM public.goods_receipt_lines
        WHERE receipt_line_id = 'GRL-LIVE-TEST-001'
          AND receipt_id = 'GR-LIVE-TEST-001'
          AND po_id = 'PO-LIVE-TEST-001'
          AND po_line_id = 'POL-LIVE-TEST-001'
          AND quantity_received = 100
          AND quantity_rejected = 0
    ) THEN
        RAISE EXCEPTION 'Live fixture receipt line 1 mismatch';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM public.goods_receipt_lines
        WHERE receipt_line_id = 'GRL-LIVE-TEST-002'
          AND receipt_id = 'GR-LIVE-TEST-001'
          AND po_id = 'PO-LIVE-TEST-001'
          AND po_line_id = 'POL-LIVE-TEST-002'
          AND quantity_received = 30
          AND quantity_rejected = 0
    ) THEN
        RAISE EXCEPTION 'Live fixture receipt line 2 mismatch';
    END IF;
END
$$;

-- Validate complete invoice header and line data.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.supplier_invoices
        WHERE invoice_id = 'INV-10482'
          AND supplier_id = 'SUP-LIVE-TEST-001'
          AND po_id = 'PO-LIVE-TEST-001'
          AND supplier_invoice_number = 'SYNTH-INV-10482'
          AND invoice_date = DATE '2026-11-17'
          AND due_date = DATE '2026-12-17'
          AND currency_code = 'USD'
          AND total_amount = 21000
          AND status = 'SUBMITTED'
    ) THEN
        RAISE EXCEPTION 'Live fixture invoice header mismatch';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM public.supplier_invoice_lines
        WHERE invoice_line_id = 'IL-LIVE-TEST-001'
          AND invoice_id = 'INV-10482'
          AND po_id = 'PO-LIVE-TEST-001'
          AND po_line_id = 'POL-LIVE-TEST-001'
          AND line_number = 1
          AND quantity_invoiced = 100
          AND unit_price = 110
          AND line_total = 11000
    ) THEN
        RAISE EXCEPTION 'Live fixture invoice line 1 mismatch';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM public.supplier_invoice_lines
        WHERE invoice_line_id = 'IL-LIVE-TEST-002'
          AND invoice_id = 'INV-10482'
          AND po_id = 'PO-LIVE-TEST-001'
          AND po_line_id = 'POL-LIVE-TEST-002'
          AND line_number = 2
          AND quantity_invoiced = 50
          AND unit_price = 200
          AND line_total = 10000
    ) THEN
        RAISE EXCEPTION 'Live fixture invoice line 2 mismatch';
    END IF;
END
$$;

-- Fail if the existing or newly inserted scenario differs.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM public.supplier_invoices i
        JOIN public.purchase_orders p ON p.po_id = i.po_id
        JOIN public.suppliers s ON s.supplier_id = i.supplier_id
        WHERE i.invoice_id = 'INV-10482'
          AND i.po_id = 'PO-LIVE-TEST-001'
          AND i.supplier_id = 'SUP-LIVE-TEST-001'
          AND i.status = 'SUBMITTED'
          AND i.total_amount = 21000
          AND p.supplier_id = s.supplier_id
          AND p.status = 'APPROVED'
          AND s.status = 'ACTIVE'
    ) THEN
        RAISE EXCEPTION 'Live fixture header validation failed';
    END IF;

    IF (
        SELECT COUNT(*)
        FROM public.supplier_invoice_lines
        WHERE invoice_id = 'INV-10482'
    ) <> 2 THEN
        RAISE EXCEPTION 'Live fixture invoice line count mismatch';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM public.supplier_invoice_lines il
        JOIN public.purchase_order_lines pl
          ON pl.po_id = il.po_id AND pl.po_line_id = il.po_line_id
        WHERE il.invoice_line_id = 'IL-LIVE-TEST-001'
          AND il.invoice_id = 'INV-10482'
          AND il.quantity_invoiced = 100
          AND il.unit_price = 110
          AND pl.unit_price = 100
    ) THEN
        RAISE EXCEPTION 'Price exception fixture validation failed';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM public.supplier_invoice_lines il
        JOIN public.goods_receipt_lines grl
          ON grl.po_id = il.po_id AND grl.po_line_id = il.po_line_id
        JOIN public.goods_receipts gr
          ON gr.receipt_id = grl.receipt_id
        WHERE il.invoice_line_id = 'IL-LIVE-TEST-002'
          AND il.invoice_id = 'INV-10482'
          AND il.quantity_invoiced = 50
          AND il.unit_price = 200
          AND grl.quantity_received = 30
          AND grl.quantity_rejected = 0
          AND gr.status = 'POSTED'
    ) THEN
        RAISE EXCEPTION 'Receipt shortage fixture validation failed';
    END IF;
END
$$;

COMMIT;
