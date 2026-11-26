"""Read-only, role-scoped listing of finance approval requests."""

from backend.app.database import get_connection


def list_approval_requests(
    requester_id: str,
    can_approve: bool,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    """Return pending approvals for approvers or own requests for analysts."""

    if not isinstance(requester_id, str) or not requester_id.strip():
        raise ValueError("Authenticated requester identity is required.")

    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("Invalid pagination parameters.")

    if can_approve:
        where_clause = (
            "WHERE status = %s AND requested_by <> %s"
        )
        parameters = ("PENDING_APPROVAL", requester_id, limit, offset)
    else:
        where_clause = "WHERE requested_by = %s"
        parameters = (requester_id, limit, offset)

    query = f"""
        SELECT approval_id, invoice_id, proposed_action,
               requested_by, status, decided_by,
               decision_reason, created_at, decided_at
        FROM public.invoice_approval_requests
        {where_clause}
        ORDER BY created_at DESC, approval_id DESC
        LIMIT %s OFFSET %s
    """

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, parameters)
            rows = cursor.fetchall()

    columns = (
        "approval_id",
        "invoice_id",
        "proposed_action",
        "requested_by",
        "status",
        "decided_by",
        "decision_reason",
        "created_at",
        "decided_at",
    )

    return [dict(zip(columns, row)) for row in rows]
