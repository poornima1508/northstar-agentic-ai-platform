"""Read-only dashboard metrics derived from existing finance services."""

from backend.app.database import get_connection
from backend.app.services.invoice_list_service import list_invoices
from backend.app.services.invoice_matching_service import evaluate_invoice


def count_blocked_invoices() -> int:
    """Count invoices whose matching evaluation is BLOCKED."""

    blocked_count = 0
    offset = 0
    page_size = 100

    while True:
        page = list_invoices(limit=page_size, offset=offset)

        for invoice in page["items"]:
            evaluation = evaluate_invoice(invoice["invoice_id"])

            if evaluation["evaluation_status"] == "BLOCKED":
                blocked_count += 1

        offset += len(page["items"])

        if offset >= page["total"]:
            break

        if not page["items"]:
            raise RuntimeError(
                "Invoice pagination ended before all records were retrieved."
            )

    return blocked_count


def count_completed_investigations() -> int:
    """Count completed AI investigation audit events."""

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM public.invoice_audit_events
                WHERE event_type = %s
                """,
                ("INVESTIGATION_COMPLETED",),
            )

            result = cursor.fetchone()

    if result is None:
        raise RuntimeError("Investigation count query returned no result.")

    return result[0]


def count_pending_approvals(
    requester_id: str,
    can_approve: bool,
) -> int:
    """Count pending approvals visible to the authenticated user."""

    if not isinstance(requester_id, str) or not requester_id.strip():
        raise ValueError("Authenticated requester identity is required.")

    if not isinstance(can_approve, bool):
        raise ValueError("Approval permission must be a boolean.")

    if can_approve:
        query = """
            SELECT COUNT(*)
            FROM public.invoice_approval_requests
            WHERE status = %s
              AND requested_by <> %s
        """
    else:
        query = """
            SELECT COUNT(*)
            FROM public.invoice_approval_requests
            WHERE status = %s
              AND requested_by = %s
        """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                query,
                ("PENDING_APPROVAL", requester_id),
            )
            result = cursor.fetchone()

    if result is None:
        raise RuntimeError("Pending approval count query returned no result.")

    return result[0]
