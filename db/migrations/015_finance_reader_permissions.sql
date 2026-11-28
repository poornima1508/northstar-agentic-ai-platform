-- Northstar Finance Intelligence
-- Dedicated read-only Finance Investigation Agent permissions
--
-- REVIEW REQUIRED: Test before production deployment.
-- Provision login credentials separately.
-- Never expose Finance Reader credentials to an LLM.
-- This migration targets the isolated test database.

BEGIN;

-- Prevent execution against an unintended database.
DO $$
BEGIN
    IF current_database() <> 'northstar_finance_test' THEN
        RAISE EXCEPTION
            'Migration 015 requires northstar_finance_test';
    END IF;
END
$$;

-- Fail closed if an existing Finance Reader role has elevated attributes.
-- Do not silently downgrade an unexpectedly privileged existing role.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_catalog.pg_roles
        WHERE rolname IN (
            'northstar_finance_reader',
            'northstar_finance_reader_login'
        )
        AND (
            rolsuper
            OR rolcreatedb
            OR rolcreaterole
            OR rolreplication
            OR rolbypassrls
        )
    ) THEN
        RAISE EXCEPTION
            'Existing Finance Reader role has unexpected elevated privileges';
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_finance_reader'
    ) THEN
        CREATE ROLE northstar_finance_reader
            NOLOGIN NOSUPERUSER NOCREATEDB
            NOCREATEROLE NOINHERIT NOREPLICATION;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_roles
        WHERE rolname = 'northstar_finance_reader_login'
    ) THEN
        CREATE ROLE northstar_finance_reader_login
            LOGIN NOSUPERUSER NOCREATEDB
            NOCREATEROLE NOINHERIT NOREPLICATION;
    END IF;
END
$$;


-- Enforce restricted attributes even when roles already exist.
-- PostgreSQL roles are cluster-wide; review before deployment.
ALTER ROLE northstar_finance_reader
    NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOREPLICATION NOBYPASSRLS;

ALTER ROLE northstar_finance_reader_login
    LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOREPLICATION NOBYPASSRLS;

-- Defense in depth for Finance Reader login sessions.
-- The application must still enforce explicit read-only transactions.
ALTER ROLE northstar_finance_reader_login
    IN DATABASE northstar_finance_test
    SET default_transaction_read_only = on;

-- Reject unexpected Finance Reader role memberships.
-- Existing unexpected memberships require manual security review.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_catalog.pg_auth_members membership
        JOIN pg_catalog.pg_roles member_role
            ON member_role.oid = membership.member
        JOIN pg_catalog.pg_roles granted_role
            ON granted_role.oid = membership.roleid
        WHERE (
            member_role.rolname IN (
                'northstar_finance_reader',
                'northstar_finance_reader_login'
            )
            OR granted_role.rolname IN (
                'northstar_finance_reader',
                'northstar_finance_reader_login'
            )
        )
        AND NOT (
            member_role.rolname = 'northstar_finance_reader_login'
            AND granted_role.rolname = 'northstar_finance_reader'
            AND membership.inherit_option = FALSE
            AND membership.set_option = TRUE
            AND membership.admin_option = FALSE
        )
    ) THEN
        RAISE EXCEPTION
            'Unexpected Finance Reader role membership detected';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE northstar_finance_test
TO northstar_finance_reader_login;

GRANT USAGE ON SCHEMA public
TO northstar_finance_reader;

-- Fail closed if column-level Finance Reader permissions already exist.
-- Prevent this bootstrap migration from restoring broad table access.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_catalog.pg_attribute AS a
        JOIN pg_catalog.pg_class AS c
          ON c.oid = a.attrelid
        JOIN pg_catalog.pg_namespace AS n
          ON n.oid = c.relnamespace
        CROSS JOIN LATERAL aclexplode(a.attacl) AS acl
        JOIN pg_catalog.pg_roles AS r
          ON r.oid = acl.grantee
        WHERE n.nspname = 'public'
          AND c.relname IN (
              'supplier_invoices',
              'supplier_invoice_lines',
              'purchase_order_lines',
              'goods_receipts',
              'goods_receipt_lines'
          )
          AND r.rolname = 'northstar_finance_reader'
          AND acl.privilege_type = 'SELECT'
          AND a.attnum > 0
          AND NOT a.attisdropped
    ) THEN
        RAISE EXCEPTION
            'Migration 015 cannot run after column-level Finance Reader grants';
    END IF;
END
$$;

GRANT SELECT ON
    public.supplier_invoices,
    public.supplier_invoice_lines,
    public.purchase_order_lines,
    public.goods_receipts,
    public.goods_receipt_lines
TO northstar_finance_reader;

GRANT northstar_finance_reader
TO northstar_finance_reader_login
WITH INHERIT FALSE, SET TRUE;


-- Verify the required Finance Reader membership after granting it.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_catalog.pg_auth_members membership
        JOIN pg_catalog.pg_roles member_role
            ON member_role.oid = membership.member
        JOIN pg_catalog.pg_roles granted_role
            ON granted_role.oid = membership.roleid
        WHERE member_role.rolname = 'northstar_finance_reader_login'
          AND granted_role.rolname = 'northstar_finance_reader'
          AND membership.inherit_option = FALSE
          AND membership.set_option = TRUE
          AND membership.admin_option = FALSE
    ) THEN
        RAISE EXCEPTION
            'Required Finance Reader membership is missing or misconfigured';
    END IF;
END
$$;

COMMIT;
