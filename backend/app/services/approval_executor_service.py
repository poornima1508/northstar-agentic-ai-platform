"""Transactional approval decisions for the isolated executor."""

from backend.app.approval_database import get_approval_connection
from backend.app.services.approval_limit_policy import validate_ap_manager_approval
from backend.app.security.rbac import Permission, has_permission
from backend.app.services.approval_workflow import (
    ApprovalDecision,
    ApprovalRequest,
    ApprovalStatus,
    validate_approval_decision,
)


def execute_approval_decision(
    approval_id: int,
    approver_id: str,
    decision_status: str,
    reason: str,
) -> dict:
    """Record an authorized approval decision and audit event atomically.

    The caller must independently verify the approver's JWT and permission.
    """

    if type(approval_id) is not int or approval_id <= 0:
        raise ValueError("Invalid approval ID.")

    if not isinstance(approver_id, str) or not approver_id.strip():
        raise ValueError("Verified approver identity is required.")

    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("Decision reason is required.")

    status = ApprovalStatus(decision_status)

    if status not in (ApprovalStatus.APPROVED, ApprovalStatus.REJECTED):
        raise ValueError("Decision must be APPROVED or REJECTED.")

    approver_id = approver_id.strip()
    reason = reason.strip()

    with get_approval_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT approval_id, invoice_id, proposed_action,
                       requested_by, status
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
                decided_by=approver_id,
                status=status,
                reason=reason,
            )

            validate_approval_decision(
                request,
                decision,
                "finance_approver",
            )

            if request.requested_by == approver_id:
                raise PermissionError(
                    "Requesters cannot approve their own requests."
                )

            if status == ApprovalStatus.APPROVED:
                cursor.execute(
                    """
                    SELECT total_amount, currency_code
                    FROM public.supplier_invoices
                    WHERE invoice_id = %s
                    """,
                    (request.invoice_id,),
                )
                invoice = cursor.fetchone()

                if invoice is None:
                    raise ValueError("Invoice not found.")

                amount, currency = invoice

                if currency is None or currency.strip() != "USD":
                    raise PermissionError(
                        "AP Manager approval requires a USD invoice."
                    )

                validate_ap_manager_approval(
                    amount,
                    status.value,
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
                (status.value, approver_id, reason, approval_id),
            )

            updated = cursor.fetchone()

            if updated is None:
                raise ValueError("Approval request is no longer pending.")

            cursor.execute(
                """
                INSERT INTO public.invoice_audit_events
                    (invoice_id, event_type, actor_id,
                     actor_type, event_data)
                VALUES (%s, %s, %s, %s, %s::jsonb)
                """,
                (
                    updated[1],
                    "APPROVAL_DECISION_RECORDED",
                    approver_id,
                    "USER",
                    __import__("json").dumps({
                        "approval_id": updated[0],
                        "status": updated[2],
                        "reason": reason,
                    }),
                ),
            )

    return {
        "approval_id": updated[0],
        "invoice_id": updated[1],
        "status": updated[2],
        "decided_by": updated[3],
    }
