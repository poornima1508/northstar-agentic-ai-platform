"""Database-backed audit events for finance investigations."""

import json

from backend.app.database import get_connection


ALLOWED_ACTOR_TYPES = {"USER", "AI_AGENT", "SYSTEM"}


def record_audit_event(
    invoice_id: str,
    event_type: str,
    actor_id: str,
    actor_type: str,
    event_data: dict,
    request_id: str | None = None,
) -> dict:
    """Record one audit event without modifying invoice state."""

    for field_name, value in {
        "invoice_id": invoice_id,
        "event_type": event_type,
        "actor_id": actor_id,
    }.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} must be a non-empty string")

    if actor_type not in ALLOWED_ACTOR_TYPES:
        raise ValueError("Invalid actor_type")

    if not isinstance(event_data, dict):
        raise ValueError("event_data must be a dictionary")

    if request_id is not None and not isinstance(request_id, str):
        raise ValueError("request_id must be a string or None")

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO public.invoice_audit_events (
                    invoice_id,
                    event_type,
                    actor_id,
                    actor_type,
                    request_id,
                    event_data
                )
                VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                RETURNING event_id, created_at
                """,
                (
                    invoice_id,
                    event_type,
                    actor_id,
                    actor_type,
                    request_id,
                    json.dumps(event_data),
                ),
            )

            event_id, created_at = cursor.fetchone()

    return {
        "event_id": event_id,
        "invoice_id": invoice_id,
        "event_type": event_type,
        "actor_id": actor_id,
        "actor_type": actor_type,
        "request_id": request_id,
        "created_at": created_at.isoformat(),
    }


def insert_audit_event_in_transaction(
    connection,
    invoice_id: str,
    event_type: str,
    actor_id: str,
    actor_type: str,
    event_data: dict,
    request_id: str | None = None,
) -> dict:
    """Insert an audit event using a caller-managed transaction."""

    for field_name, value in {
        "invoice_id": invoice_id,
        "event_type": event_type,
        "actor_id": actor_id,
    }.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} must be a non-empty string")

    if actor_type not in ALLOWED_ACTOR_TYPES:
        raise ValueError("Invalid actor_type")

    if not isinstance(event_data, dict):
        raise ValueError("event_data must be a dictionary")

    if request_id is not None and not isinstance(request_id, str):
        raise ValueError("request_id must be a string or None")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO public.invoice_audit_events (
                invoice_id,
                event_type,
                actor_id,
                actor_type,
                request_id,
                event_data
            )
            VALUES (%s, %s, %s, %s, %s, %s::jsonb)
            RETURNING event_id, created_at
            """,
            (
                invoice_id,
                event_type,
                actor_id,
                actor_type,
                request_id,
                json.dumps(event_data),
            ),
        )
        event_id, created_at = cursor.fetchone()

    return {
        "event_id": event_id,
        "invoice_id": invoice_id,
        "event_type": event_type,
        "actor_id": actor_id,
        "actor_type": actor_type,
        "request_id": request_id,
        "created_at": created_at.isoformat(),
    }

def list_user_audit_events(
    actor_id: str,
    invoice_id: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    """List audit events directly attributed to one authenticated user."""

    if not isinstance(actor_id, str) or not actor_id.strip():
        raise ValueError("Authenticated actor identity is required.")

    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("Invalid pagination parameters.")

    if invoice_id is not None:
        if not isinstance(invoice_id, str) or not invoice_id.strip():
            raise ValueError("Invoice ID must be non-empty.")

    conditions = ["actor_type = %s", "actor_id = %s"]
    parameters = ["USER", actor_id.strip()]

    if invoice_id is not None:
        conditions.append("invoice_id = %s")
        parameters.append(invoice_id.strip())

    where_clause = " AND ".join(conditions)

    query = f"""
        SELECT
            event_id,
            invoice_id,
            event_type,
            actor_id,
            actor_type,
            request_id,
            event_data,
            created_at
        FROM public.invoice_audit_events
        WHERE {where_clause}
        ORDER BY created_at DESC, event_id DESC
        LIMIT %s OFFSET %s
    """

    parameters.extend([limit, offset])

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, tuple(parameters))
            rows = cursor.fetchall()

    columns = (
        "event_id",
        "invoice_id",
        "event_type",
        "actor_id",
        "actor_type",
        "request_id",
        "event_data",
        "created_at",
    )

    return [dict(zip(columns, row)) for row in rows]
