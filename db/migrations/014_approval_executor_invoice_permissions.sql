-- Northstar Finance Intelligence
-- Grant the approval executor only the invoice columns required for approval checks.
-- Apply after migrations 010 and 011; review before production deployment.
BEGIN;
GRANT SELECT (invoice_id, total_amount, currency_code)
ON public.supplier_invoices
TO northstar_approval_executor;
COMMIT;
