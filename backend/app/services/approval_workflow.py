"""Approval workflow domain models for human-reviewed finance actions."""

from dataclasses import dataclass
from enum import StrEnum


class ApprovalStatus(StrEnum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


@dataclass(frozen=True)
class ApprovalRequest:
    request_id: str
    invoice_id: str
    proposed_action: str
    requested_by: str
    status: ApprovalStatus = ApprovalStatus.PENDING_APPROVAL


@dataclass(frozen=True)
class ApprovalDecision:
    request_id: str
    decided_by: str
    status: ApprovalStatus
    reason: str


def validate_approval_decision(
    request: ApprovalRequest,
    decision: ApprovalDecision,
    actor_role: str,
) -> None:
    """Validate a human approval decision without changing financial data."""
    from backend.app.security.rbac import Permission, has_permission

    if not has_permission(actor_role, Permission.APPROVE_ACTION):
        raise PermissionError("Actor is not authorized to approve actions.")

    if request.status != ApprovalStatus.PENDING_APPROVAL:
        raise ValueError("Approval request is not pending.")

    if decision.request_id != request.request_id:
        raise ValueError("Approval decision does not match the request.")

    if decision.status not in (
        ApprovalStatus.APPROVED,
        ApprovalStatus.REJECTED,
    ):
        raise ValueError("Decision must be APPROVED or REJECTED.")

    if not decision.decided_by.strip():
        raise ValueError("Approver identity is required.")

    if not decision.reason.strip():
        raise ValueError("Approval decision reason is required.")
