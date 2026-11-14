-- Northstar Finance Intelligence
-- Reproducible least-privilege permissions.
-- REVIEW REQUIRED: Do not deploy without environment-specific review.
-- Requires roles to be provisioned separately.
-- Does not install or grant EXECUTE on experimental migration 008.

BEGIN;

GRANT USAGE ON SCHEMA public TO northstar_api_login;
GRANT USAGE ON SCHEMA public TO northstar_approval_owner;

GRANT SELECT, INSERT
ON public.invoice_approval_requests
TO northstar_api_login;

REVOKE UPDATE, DELETE
ON public.invoice_approval_requests
FROM northstar_api_login;

GRANT SELECT
ON public.invoice_approval_requests
TO northstar_approval_owner;

GRANT UPDATE (
    status,
    decided_by,
    decision_reason,
    decided_at
)
ON public.invoice_approval_requests
TO northstar_approval_owner;

GRANT INSERT
ON public.invoice_audit_events
TO northstar_api_login, northstar_approval_owner;

-- Allow INSERT ... RETURNING without granting full-table SELECT.
GRANT SELECT (event_id, created_at)
ON public.invoice_audit_events
TO northstar_api_login;

GRANT USAGE
ON SEQUENCE public.invoice_approval_requests_approval_id_seq
TO northstar_api_login;

GRANT USAGE
ON SEQUENCE public.invoice_audit_events_event_id_seq
TO northstar_api_login, northstar_approval_owner;

COMMIT;
