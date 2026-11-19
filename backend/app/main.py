import logging
import uuid

from fastapi import Depends, FastAPI, HTTPException, Request
from backend.app.security.api_rbac import require_api_permission
from backend.app.security.rbac import Permission

from backend.app.database import get_connection
from backend.app.logging_config import configure_logging
from backend.app.services.invoice_matching_service import evaluate_invoice
from backend.app.services.invoice_list_service import list_invoices
from backend.app.services.approval_service import create_approval_request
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

    from backend.app.agents.mcp_finance_investigation_graph import (
        mcp_finance_graph,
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
        result = await mcp_finance_graph.ainvoke({
            "invoice_id": invoice_id,
            "actor_id": actor_id.strip(), "actor_type": "USER",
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
        "ai_explanation": result["ai_explanation"],
        "model": result["model"],
        "read_only": result["read_only"],
        "audit_event_id": result["audit_event_id"],
        "request_id": request_id,
    }
