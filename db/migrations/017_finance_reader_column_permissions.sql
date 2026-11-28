-- Northstar Finance Intelligence
-- Restrict Finance Reader to explicitly approved columns.
-- Apply only to northstar_finance_test after review.

BEGIN;

DO $$
BEGIN
    IF current_database() <> 'northstar_finance_test' THEN
        RAISE EXCEPTION
            'Migration 017 is restricted to northstar_finance_test';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_finance_reader'
          AND NOT rolsuper
          AND NOT rolcreatedb
          AND NOT rolcreaterole
          AND NOT rolreplication
          AND NOT rolbypassrls
    ) THEN
        RAISE EXCEPTION 'Finance Reader role missing or elevated';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_finance_reader_login'
          AND rolcanlogin
          AND NOT rolsuper
          AND NOT rolcreatedb
          AND NOT rolcreaterole
          AND NOT rolreplication
          AND NOT rolbypassrls
    ) THEN
        RAISE EXCEPTION 'Finance Reader login missing or elevated';
    END IF;

    IF (
        SELECT COUNT(*)
        FROM pg_catalog.pg_auth_members m
        JOIN pg_catalog.pg_roles member_role
          ON member_role.oid = m.member
        WHERE member_role.rolname = 'northstar_finance_reader_login'
    ) <> 1 THEN
        RAISE EXCEPTION 'Unexpected Finance Reader login memberships';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_auth_members m
        JOIN pg_catalog.pg_roles member_role
          ON member_role.oid = m.member
        JOIN pg_catalog.pg_roles granted_role
          ON granted_role.oid = m.roleid
        WHERE member_role.rolname = 'northstar_finance_reader_login'
          AND granted_role.rolname = 'northstar_finance_reader'
          AND m.inherit_option = FALSE
          AND m.set_option = TRUE
          AND m.admin_option = FALSE
    ) THEN
        RAISE EXCEPTION 'Finance Reader membership is misconfigured';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pg_catalog.pg_auth_members m
        JOIN pg_catalog.pg_roles member_role
          ON member_role.oid = m.member
        WHERE member_role.rolname = 'northstar_finance_reader'
    ) THEN
        RAISE EXCEPTION 'Finance Reader role has unexpected memberships';
    END IF;
END
$$;

-- Remove broad table-level SELECT privileges.

REVOKE SELECT ON
    public.supplier_invoices,
    public.supplier_invoice_lines,
    public.purchase_order_lines,
    public.goods_receipts,
    public.goods_receipt_lines
FROM northstar_finance_reader;

-- Supplier invoice headers.

GRANT SELECT (
    invoice_id,
    status
) ON public.supplier_invoices
TO northstar_finance_reader;

-- Supplier invoice lines.

GRANT SELECT (
    invoice_line_id,
    invoice_id,
    po_id,
    po_line_id,
    line_number,
    quantity_invoiced,
    unit_price
) ON public.supplier_invoice_lines
TO northstar_finance_reader;

-- Purchase order lines.

GRANT SELECT (
    po_id,
    po_line_id,
    item_description,
    quantity_ordered,
    unit_price
) ON public.purchase_order_lines
TO northstar_finance_reader;

-- Goods receipts.

GRANT SELECT (
    receipt_id,
    po_id,
    status
) ON public.goods_receipts
TO northstar_finance_reader;

-- Goods receipt lines.

GRANT SELECT (
    receipt_id,
    po_id,
    po_line_id,
    quantity_received
) ON public.goods_receipt_lines
TO northstar_finance_reader;

COMMIT;
