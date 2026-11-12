import logging
import uuid

from fastapi import Depends, FastAPI, HTTPException, Request
from backend.app.security.api_rbac import require_api_permission
from backend.app.security.rbac import Permission

from backend.app.database import get_connection
from backend.app.logging_config import configure_logging
from backend.app.services.invoice_matching_service import evaluate_invoice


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
