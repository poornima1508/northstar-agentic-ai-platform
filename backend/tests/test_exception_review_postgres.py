"""PostgreSQL integration tests for exception-review approvals."""

from unittest.mock import patch

from backend.app.services.approval_service import create_approval_request
from backend.tests.helpers.rollback_connection import RollbackOnlyConnection


def test_create_exception_review_request_rolls_back():
    """Verify approval and audit creation without committing either."""

    captured = {}

    def inspect_before_rollback(connection):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT approval_id, invoice_id, status, action_type
                FROM public.invoice_approval_requests
                WHERE requested_by = %s
                ORDER BY approval_id DESC
                LIMIT 1
            """, ("integration-test-requester",))

            approval = cursor.fetchone()
            assert approval is not None

            captured["approval_id"] = approval[0]

            assert approval[1] == "INV-10482"
            assert approval[2] == "PENDING_APPROVAL"
            assert approval[3] == "EXCEPTION_REVIEW"

            cursor.execute("""
                SELECT event_type, actor_id, actor_type, event_data, request_id
                FROM public.invoice_audit_events
                WHERE invoice_id = %s
                  AND event_type = %s
                  AND event_data->>'approval_id' = %s
            """, (
                "INV-10482",
                "APPROVAL_REQUEST_CREATED",
                str(approval[0]),
            ))

            audit = cursor.fetchone()
            assert audit is not None

            assert audit[0] == "APPROVAL_REQUEST_CREATED"
            assert audit[1] == "integration-test-requester"
            assert audit[2] == "USER"
            assert audit[3]["status"] == "PENDING_APPROVAL"
            assert audit[4] == "integration-correlation-test-123"

            captured["audit_verified"] = True

    def test_connection():
        return RollbackOnlyConnection(
            before_rollback=inspect_before_rollback
        )

    with patch(
        "backend.app.services.approval_service.get_connection",
        side_effect=test_connection,
    ):
        result = create_approval_request(
            invoice_id="INV-10482",
            proposed_action="REVIEW_EXCEPTION",
            requested_by="integration-test-requester",
            request_id="integration-correlation-test-123",
        )

    assert result["approval_id"] == captured["approval_id"]
    assert result["status"] == "PENDING_APPROVAL"
    assert captured["audit_verified"] is True

    with RollbackOnlyConnection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (captured["approval_id"],))

            assert cursor.fetchone()[0] == 0

            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_audit_events
                WHERE event_type = 'APPROVAL_REQUEST_CREATED'
                  AND event_data->>'approval_id' = %s
            """, (str(captured["approval_id"]),))

            assert cursor.fetchone()[0] == 0


def test_approve_exception_review_audit_events_and_transaction_rollback():
    """Verify a real approval decision and audit events without committing."""

    from backend.app.services.approval_service import decide_approval_request
    from backend.tests.helpers.shared_transaction import SharedTestTransaction

    with SharedTestTransaction() as transaction:
        with patch(
            "backend.app.services.approval_service.get_connection",
            side_effect=transaction.get_connection,
        ):
            created = create_approval_request(
                invoice_id="INV-10482",
                proposed_action="REVIEW_EXCEPTION",
                requested_by="integration-requester",
            )

            approval_id = created["approval_id"]

            decision = decide_approval_request(
                approval_id=approval_id,
                decided_by="integration-approver",
                actor_role="finance_approver",
                decision_status="APPROVED",
                reason="Exception reviewed and accepted.",
            )

        assert decision["approval_id"] == approval_id
        assert decision["status"] == "APPROVED"
        assert decision["decided_by"] == "integration-approver"

        with transaction.cursor() as cursor:
            cursor.execute("""
                SELECT status, action_type, decided_by, decision_reason
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            row = cursor.fetchone()

            assert row == (
                "APPROVED",
                "EXCEPTION_REVIEW",
                "integration-approver",
                "Exception reviewed and accepted.",
            )

            cursor.execute("""
                SELECT event_type, actor_id, event_data
                FROM public.invoice_audit_events
                WHERE invoice_id = %s
                  AND event_data->>'approval_id' = %s
                  AND event_type IN (
                      'APPROVAL_REQUEST_CREATED',
                      'APPROVAL_DECISION_RECORDED'
                  )
                ORDER BY event_id
            """, ("INV-10482", str(approval_id)))

            events = cursor.fetchall()

            assert len(events) == 2
            assert events[0][0] == "APPROVAL_REQUEST_CREATED"
            assert events[0][1] == "integration-requester"
            assert events[1][0] == "APPROVAL_DECISION_RECORDED"
            assert events[1][1] == "integration-approver"
            assert events[1][2]["status"] == "APPROVED"

    # The shared transaction has now rolled back.
    with RollbackOnlyConnection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone()[0] == 0

            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_audit_events
                WHERE event_data->>'approval_id' = %s
                  AND event_type IN (
                      'APPROVAL_REQUEST_CREATED',
                      'APPROVAL_DECISION_RECORDED'
                  )
            """, (str(approval_id),))

            assert cursor.fetchone()[0] == 0


def test_approve_exception_review_with_audit_and_rollback():
    """Verify a real approval decision and audit events without committing."""

    from backend.app.services.approval_service import decide_approval_request
    from backend.tests.helpers.shared_transaction import SharedTestTransaction

    with SharedTestTransaction() as transaction:
        with patch(
            "backend.app.services.approval_service.get_connection",
            side_effect=transaction.get_connection,
        ):
            created = create_approval_request(
                invoice_id="INV-10482",
                proposed_action="REVIEW_EXCEPTION",
                requested_by="integration-requester",
            )

            approval_id = created["approval_id"]

            decision = decide_approval_request(
                approval_id=approval_id,
                decided_by="integration-approver",
                actor_role="finance_approver",
                decision_status="APPROVED",
                reason="Exception reviewed and accepted.",
                request_id="integration-decision-correlation-123",
            )

        assert decision["approval_id"] == approval_id
        assert decision["status"] == "APPROVED"
        assert decision["decided_by"] == "integration-approver"

        with transaction.cursor() as cursor:
            cursor.execute("""
                SELECT status, action_type, decided_by, decision_reason
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            row = cursor.fetchone()

            assert row == (
                "APPROVED",
                "EXCEPTION_REVIEW",
                "integration-approver",
                "Exception reviewed and accepted.",
            )

            cursor.execute("""
                SELECT event_type, actor_id, event_data, request_id
                FROM public.invoice_audit_events
                WHERE invoice_id = %s
                  AND event_data->>'approval_id' = %s
                  AND event_type IN (
                      'APPROVAL_REQUEST_CREATED',
                      'APPROVAL_DECISION_RECORDED'
                  )
                ORDER BY event_id
            """, ("INV-10482", str(approval_id)))

            events = cursor.fetchall()

            assert len(events) == 2
            assert events[0][0] == "APPROVAL_REQUEST_CREATED"
            assert events[0][1] == "integration-requester"
            assert events[1][0] == "APPROVAL_DECISION_RECORDED"
            assert events[1][1] == "integration-approver"
            assert events[1][2]["status"] == "APPROVED"
            assert events[1][3] == "integration-decision-correlation-123"

    # The shared transaction has now rolled back.
    with RollbackOnlyConnection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone()[0] == 0

            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_audit_events
                WHERE event_data->>'approval_id' = %s
                  AND event_type IN (
                      'APPROVAL_REQUEST_CREATED',
                      'APPROVAL_DECISION_RECORDED'
                  )
            """, (str(approval_id),))

            assert cursor.fetchone()[0] == 0


def test_reject_exception_review_with_audit_and_rollback():
    """Verify rejection, audit logging, and rollback in PostgreSQL."""

    from backend.app.services.approval_service import decide_approval_request
    from backend.tests.helpers.shared_transaction import SharedTestTransaction

    with SharedTestTransaction() as transaction:
        with patch(
            "backend.app.services.approval_service.get_connection",
            side_effect=transaction.get_connection,
        ):
            created = create_approval_request(
                invoice_id="INV-10482",
                proposed_action="REVIEW_EXCEPTION",
                requested_by="integration-rejection-requester",
            )

            approval_id = created["approval_id"]

            decision = decide_approval_request(
                approval_id=approval_id,
                decided_by="integration-rejection-approver",
                actor_role="finance_approver",
                decision_status="REJECTED",
                reason="Supporting documentation is insufficient.",
            )

        assert decision["approval_id"] == approval_id
        assert decision["status"] == "REJECTED"

        with transaction.cursor() as cursor:
            cursor.execute("""
                SELECT status, decided_by, decision_reason
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone() == (
                "REJECTED",
                "integration-rejection-approver",
                "Supporting documentation is insufficient.",
            )

            cursor.execute("""
                SELECT actor_id, event_data
                FROM public.invoice_audit_events
                WHERE event_data->>'approval_id' = %s
                  AND event_type = 'APPROVAL_DECISION_RECORDED'
            """, (str(approval_id),))

            events = cursor.fetchall()

            assert len(events) == 1
            assert events[0][0] == "integration-rejection-approver"
            assert events[0][1]["status"] == "REJECTED"

    with RollbackOnlyConnection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone()[0] == 0

            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_audit_events
                WHERE event_data->>'approval_id' = %s
            """, (str(approval_id),))

            assert cursor.fetchone()[0] == 0


def test_requester_cannot_approve_own_exception_review():
    """Enforce separation of duties using real PostgreSQL records."""

    import pytest

    from backend.app.services.approval_service import decide_approval_request
    from backend.tests.helpers.shared_transaction import SharedTestTransaction

    with SharedTestTransaction() as transaction:
        with patch(
            "backend.app.services.approval_service.get_connection",
            side_effect=transaction.get_connection,
        ):
            created = create_approval_request(
                invoice_id="INV-10482",
                proposed_action="REVIEW_EXCEPTION",
                requested_by="integration-same-user",
            )

            approval_id = created["approval_id"]

            with pytest.raises(PermissionError):
                decide_approval_request(
                    approval_id=approval_id,
                    decided_by="integration-same-user",
                    actor_role="finance_approver",
                    decision_status="APPROVED",
                    reason="Attempted self-approval.",
                )

        with transaction.cursor() as cursor:
            cursor.execute("""
                SELECT status, decided_by
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone() == (
                "PENDING_APPROVAL",
                None,
            )

            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_audit_events
                WHERE event_data->>'approval_id' = %s
                  AND event_type = 'APPROVAL_DECISION_RECORDED'
            """, (str(approval_id),))

            assert cursor.fetchone()[0] == 0

    with RollbackOnlyConnection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone()[0] == 0


def test_finance_analyst_cannot_approve_exception_review():
    """Verify RBAC denies analyst decisions without changing records."""

    import pytest

    from backend.app.services.approval_service import decide_approval_request
    from backend.tests.helpers.shared_transaction import SharedTestTransaction

    with SharedTestTransaction() as transaction:
        with patch(
            "backend.app.services.approval_service.get_connection",
            side_effect=transaction.get_connection,
        ):
            created = create_approval_request(
                invoice_id="INV-10482",
                proposed_action="REVIEW_EXCEPTION",
                requested_by="integration-rbac-requester",
            )

            approval_id = created["approval_id"]

            with pytest.raises(PermissionError):
                decide_approval_request(
                    approval_id=approval_id,
                    decided_by="integration-rbac-analyst",
                    actor_role="finance_analyst",
                    decision_status="APPROVED",
                    reason="Unauthorized analyst approval attempt.",
                )

        with transaction.cursor() as cursor:
            cursor.execute("""
                SELECT status, decided_by
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone() == (
                "PENDING_APPROVAL",
                None,
            )

            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_audit_events
                WHERE event_data->>'approval_id' = %s
                  AND event_type = 'APPROVAL_DECISION_RECORDED'
            """, (str(approval_id),))

            assert cursor.fetchone()[0] == 0

    with RollbackOnlyConnection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone()[0] == 0


def test_already_approved_exception_cannot_be_approved_again():
    """Prevent duplicate decisions on an approved exception review."""

    import pytest

    from backend.app.services.approval_service import decide_approval_request
    from backend.tests.helpers.shared_transaction import SharedTestTransaction

    with SharedTestTransaction() as transaction:
        with patch(
            "backend.app.services.approval_service.get_connection",
            side_effect=transaction.get_connection,
        ):
            created = create_approval_request(
                invoice_id="INV-10482",
                proposed_action="REVIEW_EXCEPTION",
                requested_by="integration-duplicate-requester",
            )

            approval_id = created["approval_id"]

            first_decision = decide_approval_request(
                approval_id=approval_id,
                decided_by="integration-first-approver",
                actor_role="finance_approver",
                decision_status="APPROVED",
                reason="Initial exception review approved.",
            )

            assert first_decision["status"] == "APPROVED"

            with pytest.raises(ValueError):
                decide_approval_request(
                    approval_id=approval_id,
                    decided_by="integration-second-approver",
                    actor_role="finance_approver",
                    decision_status="APPROVED",
                    reason="Attempted duplicate approval.",
                )

        with transaction.cursor() as cursor:
            cursor.execute("""
                SELECT status, decided_by, decision_reason
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone() == (
                "APPROVED",
                "integration-first-approver",
                "Initial exception review approved.",
            )

            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_audit_events
                WHERE event_data->>'approval_id' = %s
                  AND event_type = 'APPROVAL_DECISION_RECORDED'
            """, (str(approval_id),))

            assert cursor.fetchone()[0] == 1

    with RollbackOnlyConnection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone()[0] == 0


def test_decision_audit_failure_rolls_back_approval_update():
    """An audit insertion failure must roll back the approval decision."""

    import pytest

    from backend.app.services import approval_service
    from backend.tests.helpers.shared_transaction import SharedTestTransaction

    with SharedTestTransaction() as transaction:
        with patch(
            "backend.app.services.approval_service.get_connection",
            side_effect=transaction.get_connection,
        ):
            created = create_approval_request(
                invoice_id="INV-10482",
                proposed_action="REVIEW_EXCEPTION",
                requested_by="integration-audit-failure-requester",
            )

            approval_id = created["approval_id"]

            # Establish a savepoint so the simulated failed service call
            # can be rolled back without losing the newly created request.
            with transaction.cursor() as cursor:
                cursor.execute("SAVEPOINT before_decision")

            with patch.object(
                approval_service,
                "insert_audit_event_in_transaction",
                side_effect=RuntimeError("Simulated audit insertion failure"),
            ):
                with pytest.raises(
                    RuntimeError,
                    match="Simulated audit insertion failure",
                ):
                    approval_service.decide_approval_request(
                        approval_id=approval_id,
                        decided_by="integration-audit-failure-approver",
                        actor_role="finance_approver",
                        decision_status="APPROVED",
                        reason="Test approval before audit failure.",
                    )

            # Our shared test helper deliberately does not commit or
            # roll back individual service contexts. Restore the savepoint.
            with transaction.cursor() as cursor:
                cursor.execute("ROLLBACK TO SAVEPOINT before_decision")

                cursor.execute("""
                    SELECT status, decided_by
                    FROM public.invoice_approval_requests
                    WHERE approval_id = %s
                """, (approval_id,))

                assert cursor.fetchone() == ("PENDING_APPROVAL", None)

                cursor.execute("""
                    SELECT COUNT(*)
                    FROM public.invoice_audit_events
                    WHERE event_data->>'approval_id' = %s
                      AND event_type = 'APPROVAL_DECISION_RECORDED'
                """, (str(approval_id),))

                assert cursor.fetchone()[0] == 0

    with RollbackOnlyConnection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*)
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
            """, (approval_id,))

            assert cursor.fetchone()[0] == 0


def test_real_connection_rolls_back_decision_when_audit_fails():
    """Verify automatic rollback when decision audit logging fails."""

    import os
    import pytest

    from backend.app import database
    from backend.app.services import approval_service

    previous_db_name = os.environ.get("DB_NAME")
    os.environ["DB_NAME"] = "northstar_finance_test"

    approval_id = None

    def verified_test_connection():
        connection = database.get_connection()

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database()")
                actual_database = cursor.fetchone()[0]

            if actual_database != "northstar_finance_test":
                raise RuntimeError(
                    "Refusing to modify a non-test database."
                )

            return connection

        except BaseException:
            connection.close()
            raise

    try:
        with patch(
            "backend.app.services.approval_service.get_connection",
            side_effect=verified_test_connection,
        ):
            created = create_approval_request(
                invoice_id="INV-10482",
                proposed_action="REVIEW_EXCEPTION",
                requested_by="integration-real-rollback-requester",
            )

            approval_id = created["approval_id"]

            with patch.object(
                approval_service,
                "insert_audit_event_in_transaction",
                side_effect=RuntimeError("Simulated audit failure"),
            ):
                with pytest.raises(
                    RuntimeError,
                    match="Simulated audit failure",
                ):
                    approval_service.decide_approval_request(
                        approval_id=approval_id,
                        decided_by="integration-real-rollback-approver",
                        actor_role="finance_approver",
                        decision_status="APPROVED",
                        reason="Testing automatic rollback.",
                    )

        with verified_test_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT status, decided_by
                    FROM public.invoice_approval_requests
                    WHERE approval_id = %s
                """, (approval_id,))

                assert cursor.fetchone() == (
                    "PENDING_APPROVAL",
                    None,
                )

                cursor.execute("""
                    SELECT COUNT(*)
                    FROM public.invoice_audit_events
                    WHERE event_data->>'approval_id' = %s
                      AND event_type = 'APPROVAL_DECISION_RECORDED'
                """, (str(approval_id),))

                assert cursor.fetchone()[0] == 0

    finally:
        try:
            if approval_id is not None:
                with verified_test_connection() as connection:
                    with connection.cursor() as cursor:
                        cursor.execute("""
                            DELETE FROM public.invoice_audit_events
                            WHERE event_data->>'approval_id' = %s
                        """, (str(approval_id),))

                        cursor.execute("""
                            DELETE FROM public.invoice_approval_requests
                            WHERE approval_id = %s
                        """, (approval_id,))
        finally:
            if previous_db_name is None:
                os.environ.pop("DB_NAME", None)
            else:
                os.environ["DB_NAME"] = previous_db_name
