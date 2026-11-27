"""Database operations for human-reviewed finance approval requests."""

from backend.app.database import get_connection
from backend.app.services.audit_service import (
    insert_audit_event_in_transaction,
)


def create_approval_request(
    invoice_id: str,
    proposed_action: str,
    requested_by: str,
    request_id: str | None = None,
) -> dict:
    """Create a pending approval request without changing invoice data."""

    if not invoice_id or not invoice_id.strip():
        raise ValueError("Invoice ID is required.")

    if not proposed_action or not proposed_action.strip():
        raise ValueError("Proposed action is required.")

    if not requested_by or not requested_by.strip():
        raise ValueError("Requester identity is required.")

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO public.invoice_approval_requests (
                    invoice_id,
                    proposed_action,
                    requested_by
                )
                VALUES (%s, %s, %s)
                RETURNING approval_id, invoice_id, proposed_action,
                          requested_by, status, created_at
                """,
                (
                    invoice_id.strip(),
                    proposed_action.strip(),
                    requested_by.strip(),
                ),
            )

            row = cursor.fetchone()

        insert_audit_event_in_transaction(
            connection=connection,
            invoice_id=row[1],
            event_type="APPROVAL_REQUEST_CREATED",
            actor_id=row[3],
            actor_type="USER",
            request_id=request_id,
            event_data={
                "approval_id": row[0],
                "proposed_action": row[2],
                "status": row[4],
            },
        )

    return {
        "approval_id": row[0],
        "invoice_id": row[1],
        "proposed_action": row[2],
        "requested_by": row[3],
        "status": row[4],
        "created_at": row[5],
    }


def decide_approval_request(
    approval_id: int,
    decided_by: str,
    actor_role: str,
    decision_status: str,
    reason: str,
    request_id: str | None = None,
) -> dict:
    """Record an authorized decision and its audit event atomically."""

    from backend.app.services.approval_workflow import (
        ApprovalDecision,
        ApprovalRequest,
        ApprovalStatus,
        validate_approval_decision,
    )

    if type(approval_id) is not int or approval_id <= 0:
        raise ValueError("Valid approval ID is required.")

    if not isinstance(decided_by, str) or not decided_by.strip():
        raise ValueError("Approver identity is required.")

    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("Decision reason is required.")

    from backend.app.security.rbac import Permission, has_permission

    if not has_permission(actor_role, Permission.APPROVE_ACTION):
        raise PermissionError("Actor is not authorized to approve actions.")

    try:
        status = ApprovalStatus(decision_status)
    except (ValueError, TypeError):
        raise ValueError("Invalid approval decision.") from None

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT approval_id, invoice_id, proposed_action,
                       requested_by, status, action_type
                FROM public.invoice_approval_requests
                WHERE approval_id = %s
                FOR UPDATE
                """,
                (approval_id,),
            )
            row = cursor.fetchone()

            if row is None:
                raise ValueError("Approval request not found.")

            request = ApprovalRequest(
                request_id=str(row[0]),
                invoice_id=row[1],
                proposed_action=row[2],
                requested_by=row[3],
                status=ApprovalStatus(row[4]),
            )

            decision = ApprovalDecision(
                request_id=str(approval_id),
                decided_by=decided_by.strip(),
                status=status,
                reason=reason.strip(),
            )

            validate_approval_decision(request, decision, actor_role)

            if request.requested_by == decision.decided_by:
                raise PermissionError(
                    "Separation of duties violation: "
                    "requester cannot approve or reject their own request."
                )

            action_type = row[5]

            if action_type != "EXCEPTION_REVIEW":
                raise PermissionError(
                    "Financial authorization is not enabled."
                )


            cursor.execute(
                """
                UPDATE public.invoice_approval_requests
                SET status = %s,
                    decided_by = %s,
                    decision_reason = %s,
                    decided_at = CURRENT_TIMESTAMP
                WHERE approval_id = %s
                  AND status = 'PENDING_APPROVAL'
                RETURNING approval_id, invoice_id, status, decided_by
                """,
                (
                    decision.status.value,
                    decision.decided_by,
                    decision.reason,
                    approval_id,
                ),
            )

            updated = cursor.fetchone()

            if updated is None:
                raise ValueError("Approval request is no longer pending.")

        insert_audit_event_in_transaction(
            connection=connection,
            invoice_id=updated[1],
            event_type="APPROVAL_DECISION_RECORDED",
            actor_id=updated[3],
            actor_type="USER",
            request_id=request_id,
            event_data={
                "approval_id": updated[0],
                "status": updated[2],
                "reason": decision.reason,
            },
        )

    return {
        "approval_id": updated[0],
        "invoice_id": updated[1],
        "status": updated[2],
        "decided_by": updated[3],
    }
