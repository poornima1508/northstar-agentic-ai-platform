"""Dedicated authenticated approval execution service.

Deploy separately from the general API with isolated credentials.
"""

from fastapi import Depends, FastAPI, HTTPException

from backend.app.security.api_auth import get_current_user
from backend.app.security.api_rbac import get_verified_roles
from backend.app.security.rbac import Permission, has_permission


app = FastAPI(
    title="Northstar Approval Executor",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


def require_approval_executor_identity(
    claims: dict = Depends(get_current_user),
) -> str:
    """Require verified identity and approval permission."""

    approver_id = claims.get("sub")

    if not isinstance(approver_id, str) or not approver_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is missing",
        )

    roles = get_verified_roles(claims)

    if not any(
        has_permission(role, Permission.APPROVE_ACTION)
        for role in roles
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient approval permissions",
        )

    return approver_id.strip()


@app.get("/health")
def health():
    """Service health endpoint without database access."""
    return {"status": "ok"}


@app.get("/approval-executor/identity")
def approval_executor_identity(
    approver_id: str = Depends(require_approval_executor_identity),
):
    """Verify approval identity without executing a decision."""
    return {
        "authenticated": True,
        "authorized": True,
        "approver_id": approver_id,
    }


from pydantic import BaseModel, Field

from backend.app.services.approval_executor_service import (
    execute_approval_decision,
)


class ExecutorDecisionRequest(BaseModel):
    model_config = {"extra": "forbid"}

    decision_status: str
    reason: str = Field(min_length=1)


@app.post("/approval-executor/decisions/{approval_id}")
def record_executor_decision(
    approval_id: int,
    decision: ExecutorDecisionRequest,
    approver_id: str = Depends(require_approval_executor_identity),
):
    """Execute a decision using independently verified approver identity."""

    try:
        return execute_approval_decision(
            approval_id=approval_id,
            approver_id=approver_id,
            decision_status=decision.decision_status,
            reason=decision.reason,
        )
    except PermissionError as error:
        raise HTTPException(
            status_code=403,
            detail=str(error),
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error
