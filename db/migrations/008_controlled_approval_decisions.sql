-- SECURITY STATUS: EXPERIMENTAL - DO NOT DEPLOY
-- This migration is for isolated security testing only.
-- The SECURITY DEFINER function accepts a caller-supplied approver
-- identity and does not independently authenticate or authorize it.
-- Do not grant EXECUTE to application roles or database login roles.
-- Do not apply this migration to production.
--
-- Controlled approval decisions with atomic audit recording.
-- Apply only after reviewing execution privileges and identity trust.

BEGIN;

CREATE OR REPLACE FUNCTION public.record_approval_decision(
    p_approval_id BIGINT,
    p_decided_by TEXT,
    p_status TEXT,
    p_reason TEXT
)
RETURNS TABLE (
    approval_id BIGINT,
    invoice_id VARCHAR(30),
    status VARCHAR(30),
    decided_by VARCHAR(100)
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    v_request RECORD;
BEGIN
    IF p_approval_id IS NULL OR p_approval_id <= 0 THEN
        RAISE EXCEPTION 'Valid approval ID is required.';
    END IF;

    IF p_decided_by IS NULL OR length(btrim(p_decided_by)) = 0 THEN
        RAISE EXCEPTION 'Approver identity is required.';
    END IF;

    IF p_status IS NULL OR p_status NOT IN ('APPROVED', 'REJECTED') THEN
        RAISE EXCEPTION 'Invalid approval decision.';
    END IF;

    IF p_reason IS NULL OR length(btrim(p_reason)) = 0 THEN
        RAISE EXCEPTION 'Decision reason is required.';
    END IF;

    SELECT a.approval_id, a.invoice_id, a.requested_by, a.status
    INTO v_request
    FROM public.invoice_approval_requests AS a
    WHERE a.approval_id = p_approval_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Approval request not found.';
    END IF;

    IF v_request.status <> 'PENDING_APPROVAL' THEN
        RAISE EXCEPTION 'Approval request is no longer pending.';
    END IF;

    IF v_request.requested_by = btrim(p_decided_by) THEN
        RAISE EXCEPTION
            'Separation of duties violation: requester cannot decide their own request.';
    END IF;

    UPDATE public.invoice_approval_requests AS a
    SET status = p_status,
        decided_by = btrim(p_decided_by),
        decision_reason = btrim(p_reason),
        decided_at = CURRENT_TIMESTAMP
    WHERE a.approval_id = p_approval_id
      AND a.status = 'PENDING_APPROVAL';

    INSERT INTO public.invoice_audit_events (
        invoice_id,
        event_type,
        actor_id,
        actor_type,
        event_data
    )
    VALUES (
        v_request.invoice_id,
        'APPROVAL_DECISION_RECORDED',
        btrim(p_decided_by),
        'USER',
        jsonb_build_object(
            'approval_id', p_approval_id,
            'status', p_status,
            'reason', btrim(p_reason)
        )
    );

    RETURN QUERY
    SELECT a.approval_id, a.invoice_id, a.status, a.decided_by
    FROM public.invoice_approval_requests AS a
    WHERE a.approval_id = p_approval_id;
END;
$$;

-- Revoke default PUBLIC execution before changing ownership.
REVOKE ALL ON FUNCTION public.record_approval_decision(
    BIGINT, TEXT, TEXT, TEXT
) FROM PUBLIC;

-- Assign ownership to the restricted non-superuser role.
ALTER FUNCTION public.record_approval_decision(
    BIGINT, TEXT, TEXT, TEXT
) OWNER TO northstar_approval_owner;

-- Execution is intentionally not granted to northstar_app.
-- Authenticated identity and authorization must be secured first.

COMMIT;
