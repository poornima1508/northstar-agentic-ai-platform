
import logging
import uuid

from fastapi import Depends, FastAPI, HTTPException, Request

from backend.app.security.api_rbac import require_api_permission
from backend.app.security.rbac import Permission

from backend.app.database import get_connection
from backend.app.logging_config import configure_logging
from backend.app.services.invoice_matching_service import evaluate_invoice
from backend.app.services.invoice_list_service import list_invoices
from backend.app.services.dashboard_metrics_service import (
    count_blocked_invoices,
    count_completed_investigations,
    count_pending_approvals,
)
from backend.app.services.approval_service import (
    create_approval_request,
    decide_approval_request,
)
from backend.app.services.approval_list_service import list_approval_requests
from backend.app.services.approval_api_models import (
    ApprovalCreationRequest,
    ApprovalDecisionRequest,
)


configure_logging()
logger = logging.getLogger("northstar.finance.api")

app = FastAPI(
    title="Northstar Finance Intelligence API",
    description="Enterprise Finance AI Agent Backend",
    version="0.1.0",
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id

    response = await call_next(request)

    response.headers["X-Request-ID"] = request_id

    logger.info(
        "Request completed",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
        },
    )

    return response


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "northstar-finance-api",
        "version": "0.1.0",
    }


@app.get("/api/v1/dashboard/metrics")
def get_dashboard_metrics(
    claims: dict = Depends(
        require_api_permission(Permission.VIEW_INVOICE)
    ),
):
    """Return role-scoped dashboard metrics for authorized users."""

    from backend.app.security.api_rbac import get_verified_roles
    from backend.app.security.rbac import has_permission

    requester_id = claims.get("sub")

    if not isinstance(requester_id, str) or not requester_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is missing",
        )

    roles = get_verified_roles(claims)

    can_approve = any(
        has_permission(role, Permission.APPROVE_ACTION)
        for role in roles
    )

    return {
        "blocked_invoices": count_blocked_invoices(),
        "ai_investigations": count_completed_investigations(),
        "pending_approvals": count_pending_approvals(
            requester_id=requester_id,
            can_approve=can_approve,
        ),
    }


@app.get("/api/v1/invoices")
def get_invoices(
    limit: int = 20,
    offset: int = 0,
    _claims: dict = Depends(
        require_api_permission(Permission.VIEW_INVOICE)
    ),
):
    """Return a paginated list of invoices for authorized users."""

    if not 1 <= limit <= 100:
        raise HTTPException(
            status_code=422,
            detail="limit must be between 1 and 100",
        )

    if offset < 0:
        raise HTTPException(
            status_code=422,
            detail="offset must be non-negative",
        )

    return list_invoices(limit=limit, offset=offset)


@app.get("/api/v1/invoices/{invoice_id}/evaluation")
def get_invoice_evaluation(
    invoice_id: str,
    _claims: dict = Depends(
        require_api_permission(Permission.VIEW_INVOICE)
    ),
):
    """Evaluate invoice matching without modifying ERP status."""

    try:
        return evaluate_invoice(invoice_id)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found or has no matching lines",
        )


@app.get("/api/v1/approvals")
def get_approval_requests(
    limit: int = 20,
    offset: int = 0,
    claims: dict = Depends(
        require_api_permission(Permission.VIEW_INVOICE)
    ),
):
    """List approvals using verified identity and role-based scoping."""

    from backend.app.security.api_rbac import get_verified_roles
    from backend.app.security.rbac import has_permission

    requester_id = claims.get("sub")

    if not isinstance(requester_id, str) or not requester_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is missing",
        )

    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(
            status_code=422,
            detail="Invalid pagination parameters",
        )

    roles = get_verified_roles(claims)

    can_approve = any(
        has_permission(role, Permission.APPROVE_ACTION)
        for role in roles
    )

    return list_approval_requests(
        requester_id=requester_id,
        can_approve=can_approve,
        limit=limit,
        offset=offset,
    )


@app.post("/api/v1/approvals", status_code=201)
def create_approval_request_endpoint(
    request: ApprovalCreationRequest,
    http_request: Request,
    claims: dict = Depends(
        require_api_permission(Permission.RUN_INVESTIGATION)
    ),
):
    """
    Create an authenticated approval request only when
    invoice matching identifies a blocked evaluation.
    """

    requester_id = claims.get("sub")

    if not isinstance(requester_id, str) or not requester_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is missing",
        )

    # Step 1: Evaluate the invoice against PO and goods receipts.
    try:
        evaluation = evaluate_invoice(request.invoice_id)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found or has no matching lines",
        ) from None

    # Step 2: Reject approval requests for invoices
    # that do not have matching exceptions.
    if evaluation["evaluation_status"] != "BLOCKED":
        raise HTTPException(
            status_code=409,
            detail=(
                "Approval requires a blocked invoice "
                "matching evaluation"
            ),
        )

    # Step 3: Create the pending approval and audit event.
    # The requester identity comes from the verified JWT.
    try:
        return create_approval_request(
            invoice_id=request.invoice_id,
            proposed_action=request.proposed_action,
            requested_by=requester_id,
            request_id=http_request.state.request_id,
        )
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid approval request",
        ) from None


# Legacy approval decision endpoint disabled.
# Financial authorization remains unavailable.


@app.post(
    "/api/v1/approvals/{approval_id}/exception-review/decision"
)
def record_exception_review_decision(
    approval_id: int,
    request: ApprovalDecisionRequest,
    http_request: Request,
    claims: dict = Depends(
        require_api_permission(Permission.APPROVE_ACTION)
    ),
):
    """Record a human exception-review decision only."""

    from backend.app.security.api_rbac import get_verified_roles
    from backend.app.security.rbac import has_permission

    approver_id = claims.get("sub")

    if not isinstance(approver_id, str) or not approver_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is missing",
        )

    roles = get_verified_roles(claims)

    approving_roles = [
        role
        for role in roles
        if has_permission(role, Permission.APPROVE_ACTION)
    ]

    if not approving_roles:
        raise HTTPException(
            status_code=403,
            detail="Permission denied",
        )

    try:
        return decide_approval_request(
            approval_id=approval_id,
            decided_by=approver_id.strip(),
            actor_role=approving_roles[0],
            decision_status=request.decision_status,
            reason=request.reason.strip(),
            request_id=http_request.state.request_id,
        )

    except PermissionError:
        raise HTTPException(
            status_code=403,
            detail="Approval decision is not permitted",
        ) from None

    except ValueError:
        raise HTTPException(
            status_code=409,
            detail="Approval request is invalid or no longer pending",
        ) from None


@app.get("/ready")
def readiness_check():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()

        return {
            "status": "ready",
            "database": "connected",
        }

    except Exception:
        logger.error("Database readiness check failed")

        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )


@app.post("/api/v1/invoices/{invoice_id}/investigations")
async def run_invoice_investigation(
    invoice_id: str,
    request: Request,
    claims: dict = Depends(
        require_api_permission(Permission.RUN_INVESTIGATION)
    ),
):
    """Run an authenticated, audited finance AI investigation."""

    from backend.app.agents.multi_agent_finance_graph import (
        multi_agent_finance_graph,
    )

    actor_id = claims.get("sub")

    if not isinstance(actor_id, str) or not actor_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is missing",
        )

    invoice_id = invoice_id.strip()

    if not invoice_id:
        raise HTTPException(
            status_code=400,
            detail="Invoice ID is required",
        )

    request_id = request.state.request_id

    try:
        result = await multi_agent_finance_graph.ainvoke({
            "invoice_id": invoice_id,
            "actor_id": actor_id.strip(),
            "actor_type": "USER",
            "request_id": request_id,
        })
    except Exception:
        logger.error(
            "Investigation workflow failed",
            extra={"request_id": request_id},
        )
        raise HTTPException(
            status_code=503,
            detail="Investigation service temporarily unavailable",
        ) from None

    return {
        "invoice_id": result["invoice_id"],
        "evaluation": result["evaluation"],
        "compliance_summary": result["compliance_summary"],
        "ai_explanation": result["ai_explanation"],
        "explanation_source": result.get("explanation_source"),
        "model": result["model"],
        "read_only": result["read_only"],
        "audit_event_id": result["audit_event_id"],
        "request_id": request_id,
    }

@app.get("/api/v1/audit-events")
def get_audit_events(
    invoice_id: str | None = None,
    limit: int = 20,
    offset: int = 0,
    claims: dict = Depends(
        require_api_permission(Permission.VIEW_AUDIT_HISTORY)
    ),
):
    """Return audit events attributed to the authenticated user."""
    from backend.app.services.audit_service import list_user_audit_events

    actor_id = claims.get("sub")

    if not isinstance(actor_id, str) or not actor_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is missing",
        )

    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(
            status_code=422,
            detail="Invalid pagination parameters",
        )

    if invoice_id is not None and not invoice_id.strip():
        raise HTTPException(
            status_code=422,
            detail="Invoice ID must be non-empty",
        )

    return list_user_audit_events(
        actor_id=actor_id.strip(),
        invoice_id=invoice_id,
        limit=limit,
        offset=offset,
    )
