import os
import uuid

from contextlib import contextmanager
from unittest.mock import patch

import pytest

from backend.app.database import get_connection
from backend.app.approval_database import get_approval_connection
from backend.app.services.approval_executor_service import (
    execute_approval_decision,
)


@pytest.mark.integration
def test_approval_service_uses_restricted_role_and_rolls_back():

    if os.getenv("DB_NAME") != "northstar_finance_test":
        pytest.skip("Requires explicit test database configuration.")

    if os.getenv("APPROVAL_DB_NAME") != "northstar_finance_test":
        pytest.skip("Requires dedicated executor test database.")

    if os.getenv("APPROVAL_DB_USER") != "northstar_approval_login":
        pytest.skip("Requires dedicated approval login.")

    if not os.getenv("APPROVAL_DB_PASSWORD"):
        pytest.skip("Requires approval executor password.")

    approver = f"rollback-test-{uuid.uuid4()}"

    # Use the real dedicated login and executor role.
    # Roll back after the service completes so no decision is committed.
    @contextmanager
    def rollback_connection():
        connection = get_approval_connection()

        class RollbackOnlyConnection:
            def __enter__(self):
                return connection

            def __exit__(self, exc_type, exc_value, traceback):
                connection.rollback()
                connection.close()
                return False

            def cursor(self, *args, **kwargs):
                return connection.cursor(*args, **kwargs)

        try:
            yield RollbackOnlyConnection()
        finally:
            if not connection.closed:
                connection.rollback()
                connection.close()

    # Find a pending request using the administrator inspection connection.
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT approval_id, requested_by
                FROM public.invoice_approval_requests
                WHERE status = 'PENDING_APPROVAL'
                  AND invoice_id = 'INV-10483'
                ORDER BY approval_id
                LIMIT 1
            """)
            row = cursor.fetchone()

    if row is None:
        pytest.skip("No pending approval available.")

    approval_id, requester = row

    if requester == approver:
        pytest.skip("Selected request belongs to test approver.")

    # Execute using the actual restricted login.
    with patch(
        "backend.app.services.approval_executor_service.get_approval_connection",
        rollback_connection,
    ):
        result = execute_approval_decision(
            approval_id=approval_id,
            approver_id=approver,
            decision_status="APPROVED",
            reason="Automated rollback integration test",
        )

    assert result["approval_id"] == approval_id
    assert result["status"] == "APPROVED"
    assert result["decided_by"] == approver

    # Verify that the database transaction was rolled back.
    with get_connection() as connection:
        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT status
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone()[0] == "PENDING_APPROVAL"

            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_audit_events
                WHERE actor_id = %s
                  AND event_type = 'APPROVAL_DECISION_RECORDED'
            """, (approver,))

            assert cursor.fetchone()[0] == 0
