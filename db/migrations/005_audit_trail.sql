-- Northstar Finance AI: invoice investigation audit trail

CREATE TABLE public.invoice_audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id VARCHAR(30) NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    actor_id VARCHAR(100) NOT NULL,
    actor_type VARCHAR(20) NOT NULL,
    request_id VARCHAR(100),
    event_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT invoice_audit_events_invoice_fkey
        FOREIGN KEY (invoice_id)
        REFERENCES public.supplier_invoices(invoice_id),

    CONSTRAINT invoice_audit_events_actor_type_check
        CHECK (actor_type IN ('USER', 'AI_AGENT', 'SYSTEM')),

    CONSTRAINT invoice_audit_events_event_type_check
        CHECK (length(trim(event_type)) > 0),

    CONSTRAINT invoice_audit_events_actor_id_check
        CHECK (length(trim(actor_id)) > 0),

    CONSTRAINT invoice_audit_events_event_data_object_check
        CHECK (jsonb_typeof(event_data) = 'object')
);

CREATE INDEX invoice_audit_events_invoice_time_idx
    ON public.invoice_audit_events (invoice_id, created_at DESC, event_id DESC);
