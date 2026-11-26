-- Northstar Finance Intelligence
-- Controlled approval action classification

BEGIN;

ALTER TABLE public.invoice_approval_requests
ADD COLUMN action_type VARCHAR(30)
NOT NULL DEFAULT 'EXCEPTION_REVIEW';

ALTER TABLE public.invoice_approval_requests
ADD CONSTRAINT approval_action_type_check
CHECK (
    action_type IN (
        'EXCEPTION_REVIEW',
        'FINANCIAL_AUTHORIZATION'
    )
);

COMMENT ON COLUMN public.invoice_approval_requests.action_type
IS 'Controlled classification; financial authorization requires separate backend policy enforcement.';

COMMIT;
