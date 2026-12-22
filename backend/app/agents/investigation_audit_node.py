"""Shared audit node for completed finance investigations."""

from backend.app.services.audit_service import record_audit_event


def record_investigation_audit(state: dict) -> dict:
    """Audit a completed investigation without changing invoice state."""

    evaluation = state["evaluation"]
    explanation = state["ai_explanation"]

    if not isinstance(explanation, str) or not explanation.strip():
        raise ValueError("Cannot audit a completed investigation without an explanation.")

    invoice_id = state["invoice_id"]

    if evaluation.get("invoice_id") != invoice_id:
        raise ValueError("Investigation invoice ID does not match ERP evidence.")

    event = record_audit_event(
        invoice_id=invoice_id,
        event_type="INVESTIGATION_COMPLETED",
        actor_id=state.get("actor_id", "northstar-finance-agent"),
        actor_type=state.get("actor_type", "AI_AGENT"),
        request_id=state.get("request_id"),
        event_data={
            "erp_invoice_status": evaluation.get("erp_invoice_status"),
            "evaluation_status": evaluation.get("evaluation_status"),
            "model": state.get("model"),
            "explanation_source": state.get("explanation_source"),
            "read_only": state.get("read_only", False),
        },
    )

    return {"audit_event_id": event["event_id"]}
