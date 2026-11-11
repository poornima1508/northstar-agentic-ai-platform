-- Enforce supplier and purchase order consistency
ALTER TABLE purchase_orders
ADD CONSTRAINT purchase_orders_po_supplier_unique
UNIQUE (po_id, supplier_id);

ALTER TABLE supplier_invoices
ADD CONSTRAINT supplier_invoices_po_supplier_fkey
FOREIGN KEY (po_id, supplier_id)
REFERENCES purchase_orders(po_id, supplier_id);

-- Enforce invoice and purchase order line consistency
ALTER TABLE supplier_invoices
ADD CONSTRAINT supplier_invoices_invoice_po_unique
UNIQUE (invoice_id, po_id);

ALTER TABLE supplier_invoice_lines
ADD COLUMN po_id VARCHAR(20);

ALTER TABLE supplier_invoice_lines
ALTER COLUMN po_id SET NOT NULL;

ALTER TABLE supplier_invoice_lines
ADD CONSTRAINT supplier_invoice_lines_invoice_po_fkey
FOREIGN KEY (invoice_id, po_id)
REFERENCES supplier_invoices(invoice_id, po_id);

ALTER TABLE supplier_invoice_lines
ADD CONSTRAINT supplier_invoice_lines_po_line_fkey
FOREIGN KEY (po_id, po_line_id)
REFERENCES purchase_order_lines(po_id, po_line_id);
