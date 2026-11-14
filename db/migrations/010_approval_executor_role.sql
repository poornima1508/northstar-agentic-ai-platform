-- Northstar Finance Intelligence
-- Dedicated approval executor database role
--
-- REVIEW REQUIRED: Do not deploy to production without security review.
-- Provision the login password separately through a secrets manager.
-- This migration does not grant access to financial data.

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_approval_executor'
    ) THEN
        CREATE ROLE northstar_approval_executor
            NOLOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOINHERIT
            NOREPLICATION;
    END IF;
END
$$;

REVOKE ALL ON SCHEMA public
FROM northstar_approval_executor;

COMMIT;
