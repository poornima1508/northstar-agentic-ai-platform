-- Northstar Finance Intelligence
-- Dedicated approval login role

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_approval_login'
    ) THEN
        EXECUTE '
            CREATE ROLE northstar_approval_login
                LOGIN
                NOSUPERUSER
                NOCREATEDB
                NOCREATEROLE
                NOINHERIT
                NOREPLICATION
        ';
    END IF;
END
$$;

-- Allow connection to the test database.
GRANT CONNECT ON DATABASE northstar_finance_test
TO northstar_approval_login;

-- Allow explicit assumption of the restricted executor role.
GRANT northstar_approval_executor
TO northstar_approval_login
WITH INHERIT FALSE, SET TRUE;

COMMIT;
