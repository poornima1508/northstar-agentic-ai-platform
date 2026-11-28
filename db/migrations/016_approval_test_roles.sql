-- Northstar Finance Intelligence
-- Isolated approval executor roles for PostgreSQL integration tests.
-- Apply only to the local test environment.

BEGIN;

-- Prevent execution against an unintended database.
DO $$
BEGIN
    IF current_database() <> 'northstar_finance_test' THEN
        RAISE EXCEPTION
            'Migration 016 requires northstar_finance_test';
    END IF;
END
$$;

-- Create missing test roles; reject unexpected existing privileges.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_catalog.pg_roles
        WHERE rolname IN (
            'northstar_approval_test_executor',
            'northstar_approval_test_login'
        )
        AND (
            rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls
        )
    ) THEN
        RAISE EXCEPTION 'Approval test role has elevated privileges';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_approval_test_executor'
    ) THEN
        CREATE ROLE northstar_approval_test_executor
            NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_approval_test_login'
    ) THEN
        CREATE ROLE northstar_approval_test_login
            LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_approval_test_executor'
          AND NOT rolcanlogin AND NOT rolinherit
    ) OR NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_approval_test_login'
          AND rolcanlogin AND NOT rolinherit
    ) THEN
        RAISE EXCEPTION 'Approval test role attributes are invalid';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE northstar_finance_test
TO northstar_approval_test_login;

GRANT northstar_approval_test_executor
TO northstar_approval_test_login
WITH INHERIT FALSE, SET TRUE, ADMIN FALSE;

GRANT USAGE ON SCHEMA public
TO northstar_approval_test_executor;

GRANT SELECT ON public.invoice_approval_requests
TO northstar_approval_test_executor;

GRANT UPDATE (
    status,
    decided_by,
    decision_reason,
    decided_at
) ON public.invoice_approval_requests
TO northstar_approval_test_executor;

GRANT INSERT ON public.invoice_audit_events
TO northstar_approval_test_executor;

GRANT USAGE ON SEQUENCE public.invoice_audit_events_event_id_seq
TO northstar_approval_test_executor;

GRANT SELECT (
    invoice_id,
    total_amount,
    currency_code
) ON public.supplier_invoices
TO northstar_approval_test_executor;

COMMIT;
