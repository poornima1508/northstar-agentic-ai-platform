-- Northstar Finance Intelligence: human approval requests

CREATE TABLE public.invoice_approval_requests (
    approval_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    invoice_id VARCHAR(30) NOT NULL
        REFERENCES public.supplier_invoices(invoice_id),

    proposed_action VARCHAR(100) NOT NULL,

    requested_by VARCHAR(100) NOT NULL,

    status VARCHAR(30) NOT NULL DEFAULT 'PENDING_APPROVAL',

    decided_by VARCHAR(100),

    decision_reason TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    decided_at TIMESTAMPTZ,

    CONSTRAINT approval_status_check
        CHECK (
            status IN (
                'PENDING_APPROVAL',
                'APPROVED',
                'REJECTED'
            )
        ),

    CONSTRAINT approval_action_not_blank
        CHECK (length(trim(proposed_action)) > 0),

    CONSTRAINT approval_requester_not_blank
        CHECK (length(trim(requested_by)) > 0),

    CONSTRAINT approval_decision_consistency
        CHECK (
            (
                status = 'PENDING_APPROVAL'
                AND decided_by IS NULL
                AND decision_reason IS NULL
                AND decided_at IS NULL
            )
            OR
            (
                status IN ('APPROVED', 'REJECTED')
                AND decided_by IS NOT NULL
                AND length(trim(decided_by)) > 0
                AND decision_reason IS NOT NULL
                AND length(trim(decision_reason)) > 0
                AND decided_at IS NOT NULL
            )
        )
);

CREATE INDEX invoice_approval_requests_invoice_idx
    ON public.invoice_approval_requests (
        invoice_id,
        created_at DESC
    );
