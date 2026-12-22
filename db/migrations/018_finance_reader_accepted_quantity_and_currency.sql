-- Northstar Finance Intelligence
-- Let the Finance Reader see two more columns, still read-only:
--   quantity_rejected: so matching counts accepted goods, not all received goods
--   currency_code:     so explanations never have to guess the currency
-- Apply after migration 017, in the same database.

BEGIN;

DO $$
BEGIN
    IF current_database() <> 'northstar_finance_test' THEN
        RAISE EXCEPTION
            'Migration 018 is restricted to northstar_finance_test';
    END IF;
END
$$;

GRANT SELECT (quantity_rejected)
ON public.goods_receipt_lines
TO northstar_finance_reader;

GRANT SELECT (currency_code)
ON public.supplier_invoices
TO northstar_finance_reader;

COMMIT;
