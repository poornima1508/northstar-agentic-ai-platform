-- Northstar Finance Intelligence
-- Dedicated approval executor permissions
--
-- REVIEW REQUIRED: Test before deployment.
-- The executor must run behind an independently authenticated,
-- isolated approval service.
-- Never expose these credentials to the general API or AI agents.

BEGIN;

GRANT CONNECT ON DATABASE northstar_finance_test
TO northstar_approval_executor;

GRANT USAGE ON SCHEMA public
TO northstar_approval_executor;

GRANT SELECT ON public.invoice_approval_requests
TO northstar_approval_executor;

GRANT UPDATE (
    status,
    decided_by,
    decision_reason,
    decided_at
)
ON public.invoice_approval_requests
TO northstar_approval_executor;

GRANT INSERT ON public.invoice_audit_events
TO northstar_approval_executor;

GRANT USAGE ON SEQUENCE public.invoice_audit_events_event_id_seq
TO northstar_approval_executor;

COMMIT;
