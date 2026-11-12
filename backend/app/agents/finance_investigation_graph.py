"""LangGraph workflow for read-only finance investigations."""

import json
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from backend.app.tools.invoice_tools import get_invoice_evaluation
from backend.app.services.llm_service import LLMService
from backend.app.agents.investigation_audit_node import record_investigation_audit


class FinanceInvestigationState(TypedDict, total=False):
    invoice_id: str
    evaluation: dict
    ai_explanation: str
    model: str
    read_only: bool
    actor_id: str
    request_id: str
    audit_event_id: int


def retrieve_erp_evidence(state: FinanceInvestigationState) -> dict:
    """Retrieve invoice matching results from the ERP simulator."""
    invoice_id = state["invoice_id"].strip()

    if not invoice_id:
        raise ValueError("Invoice ID must not be empty.")

    tool_result = get_invoice_evaluation(invoice_id)
    evaluation = tool_result["evaluation"]

    return {"evaluation": evaluation}


def generate_ai_explanation(state: FinanceInvestigationState) -> dict:
    """Explain deterministic ERP findings using local Qwen3."""
    evidence = json.dumps(
        state["evaluation"],
        indent=2,
        default=str,
    )

    llm = LLMService()

    explanation = llm.generate(
        question=(
            f"Investigate invoice {state['invoice_id']} using only "
            "the provided ERP evidence. Clearly report the stored ERP "
            "invoice status separately from the matching evaluation "
            "status. Explain each line-level exception and confirmed "
            "price or receipt discrepancy. If matching is BLOCKED, "
            "do not claim the stored invoice status changed to BLOCKED. "
            "If matching is MATCHED, do not claim approval or payment. "
            "Recommend human review when exceptions exist. "
            "Do not invent facts or claim to modify records."
        ),
        evidence=evidence,
    )

    return {
        "ai_explanation": explanation,
        "model": llm.model_name,
        "read_only": True,
    }


def build_finance_investigation_graph():
    """Compile the finance investigation workflow."""
    graph = StateGraph(FinanceInvestigationState)

    graph.add_node("retrieve_erp_evidence", retrieve_erp_evidence)
    graph.add_node("generate_ai_explanation", generate_ai_explanation)
    graph.add_node("record_investigation_audit", record_investigation_audit)

    graph.add_edge(START, "retrieve_erp_evidence")
    graph.add_edge("retrieve_erp_evidence", "generate_ai_explanation")
    graph.add_edge("generate_ai_explanation", "record_investigation_audit")
    graph.add_edge("record_investigation_audit", END)

    return graph.compile()


finance_investigation_graph = build_finance_investigation_graph()
