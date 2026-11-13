import logging
import uuid

from fastapi import Depends, FastAPI, HTTPException, Request
from backend.app.security.api_rbac import require_api_permission
from backend.app.security.rbac import Permission

from backend.app.database import get_connection
from backend.app.logging_config import configure_logging
from backend.app.services.invoice_matching_service import evaluate_invoice
from backend.app.services.approval_service import create_approval_request, decide_approval_request
from backend.app.services.approval_api_models import ApprovalCreationRequest, ApprovalDecisionRequest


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


@app.get("/api/v1/invoices/{invoice_id}/evaluation")
def get_invoice_evaluation(
    invoice_id: str,
    _claims: dict = Depends(
        require_api_permission(Permission.VIEW_INVOICE)
    ),
):
    try:
        return evaluate_invoice(invoice_id)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found or has no matching lines",
        )





@app.post("/api/v1/approvals", status_code=201)
def create_approval_request_endpoint(
    request: ApprovalCreationRequest,
    claims: dict = Depends(
        require_api_permission(Permission.RUN_INVESTIGATION)
    ),
):
    """Create an approval request using verified user identity."""

    requester_id = claims.get("sub")

    if not isinstance(requester_id, str) or not requester_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is missing",
        )

    try:
        return create_approval_request(
            invoice_id=request.invoice_id,
            proposed_action=request.proposed_action,
            requested_by=requester_id,
        )
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid approval request",
        )

@app.post("/api/v1/approvals/{approval_id}/decision")
def submit_approval_decision(
    approval_id: int,
    decision: ApprovalDecisionRequest,
    claims: dict = Depends(
        require_api_permission(Permission.APPROVE_ACTION)
    ),
):
    """Record a decision using a verified Keycloak identity."""

    approver_id = claims.get("sub")

    if not isinstance(approver_id, str) or not approver_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is missing",
        )

    try:
        return decide_approval_request(
            approval_id=approval_id,
            decided_by=approver_id,
            actor_role="finance_approver",
            decision_status=decision.decision_status,
            reason=decision.reason,
        )
    except PermissionError:
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions",
        )
    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        )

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
