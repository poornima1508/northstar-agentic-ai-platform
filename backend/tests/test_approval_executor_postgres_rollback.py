"""Real PostgreSQL rollback test for the restricted approval executor."""

import os
from unittest.mock import patch

import pytest

from backend.app import database
from backend.app.approval_database import get_approval_connection
from backend.app.services.approval_executor_service import (
    execute_approval_decision,
)


def test_executor_rolls_back_when_audit_insert_fails():
    """An audit failure must undo the executor's approval UPDATE."""

    if os.environ.get("NORTHSTAR_ENV") != "test":
        pytest.skip("Explicit NORTHSTAR_ENV=test is required.")

    if os.environ.get("DB_NAME") != "northstar_finance_test":
        pytest.skip("Explicit DB_NAME=northstar_finance_test is required.")

    if os.environ.get("APPROVAL_DB_NAME") != "northstar_finance_test":
        pytest.skip("Explicit test executor database is required.")

    if (
        os.environ.get("APPROVAL_DB_USER") != "northstar_approval_test_login"
        or not os.environ.get("APPROVAL_DB_PASSWORD")
    ):
        pytest.skip("Restricted executor credentials are required.")

    def verified_setup_connection():
        connection = database.get_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database()")
                if cursor.fetchone()[0] != "northstar_finance_test":
                    raise RuntimeError("Refusing non-test database.")
            return connection
        except BaseException:
            connection.close()
            raise

    class AuditFailureCursor:
        def __init__(self, real_cursor):
            self.real_cursor = real_cursor

        def __enter__(self):
            self.real_cursor.__enter__()
            return self

        def __exit__(self, *args):
            return self.real_cursor.__exit__(*args)

        def execute(self, query, params=None):
            if "INSERT INTO public.invoice_audit_events" in str(query):
                raise RuntimeError("Simulated executor audit failure")
            return self.real_cursor.execute(query, params)

        def fetchone(self):
            return self.real_cursor.fetchone()

    class AuditFailureConnection:
        def __init__(self, real_connection):
            self.real_connection = real_connection

        def __enter__(self):
            self.real_connection.__enter__()
            return self

        def __exit__(self, *args):
            try:
                return self.real_connection.__exit__(*args)
            finally:
                self.real_connection.close()

        def cursor(self):
            return AuditFailureCursor(self.real_connection.cursor())

    def failing_executor_connection():
        connection = get_approval_connection()
        return AuditFailureConnection(connection)

    approval_id = None

    try:
        # Setup is committed so the executor's separate connection can see it.
        with verified_setup_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO public.invoice_approval_requests
                        (invoice_id, proposed_action, requested_by)
                    VALUES (%s, %s, %s)
                    RETURNING approval_id
                    """,
                    (
                        "INV-10483",
                        "REVIEW_INVOICE_EXCEPTION",
                        "executor-rollback-test-requester",
                    ),
                )
                approval_id = cursor.fetchone()[0]

        with patch(
            "backend.app.services.approval_executor_service."
            "get_approval_connection",
            side_effect=failing_executor_connection,
        ):
            with pytest.raises(
                RuntimeError,
                match="Simulated executor audit failure",
            ):
                execute_approval_decision(
                    approval_id=approval_id,
                    approver_id="executor-rollback-test-approver",
                    decision_status="APPROVED",
                    reason="Verify PostgreSQL transaction rollback.",
                )

        # Use a fresh connection to inspect the persisted database state.
        with verified_setup_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT status, decided_by, decision_reason, decided_at
                    FROM public.invoice_approval_requests
                    WHERE approval_id = %s
                    """,
                    (approval_id,),
                )
                assert cursor.fetchone() == (
                    "PENDING_APPROVAL",
                    None,
                    None,
                    None,
                )

                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM public.invoice_audit_events
                    WHERE event_data->>'approval_id' = %s
                      AND event_type = 'APPROVAL_DECISION_RECORDED'
                    """,
                    (str(approval_id),),
                )
                assert cursor.fetchone()[0] == 0

    finally:
        # Cleanup is limited to the approval created by this test.
        if approval_id is not None:
            with verified_setup_connection() as connection:
                with connection.cursor() as cursor:

                    cursor.execute(
                        """
                        SELECT requested_by
                        FROM public.invoice_approval_requests
                        WHERE approval_id = %s
                        FOR UPDATE
                        """,
                        (approval_id,),
                    )
                    if cursor.fetchone() != (
                        "executor-rollback-test-requester",
                    ):
                        raise RuntimeError(
                            "Refusing cleanup: approval ownership mismatch."
                        )
                    cursor.execute(
                        """
                        DELETE FROM public.invoice_audit_events
                        WHERE event_data->>'approval_id' = %s
                          AND event_type = 'APPROVAL_DECISION_RECORDED'
                          AND actor_id = %s
                        """,
                        (
                            str(approval_id),
                            "executor-rollback-test-approver",
                        ),
                    )
                    cursor.execute(
                        """
                        DELETE FROM public.invoice_approval_requests
                        WHERE approval_id = %s
                          AND requested_by = %s
                        """,
                        (
                            approval_id,
                            "executor-rollback-test-requester",
                        ),
                    )
