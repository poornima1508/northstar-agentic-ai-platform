"""LangGraph workflow for read-only finance investigations."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from backend.app.tools.invoice_tools import get_invoice_evaluation
from backend.app.services.explanation_guard import explain
from backend.app.services.llm_service import LLMService
from backend.app.agents.investigation_audit_node import record_investigation_audit


class FinanceInvestigationState(TypedDict, total=False):
    invoice_id: str
    evaluation: dict
    ai_explanation: str
    explanation_source: str
    explanation_attempts: list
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
    """Explain deterministic ERP findings with a checked model answer."""
    llm = LLMService()

    # Give only the instruction that applies, so the two cannot be mixed up.
    if state["evaluation"].get("evaluation_status") == "BLOCKED":
        ending = "Recommend human review, because the invoice is BLOCKED."
    else:
        ending = (
            "Say that the matching checks passed and that this is not an "
            "approval or payment."
        )

    result = explain(
        llm,
        question=(
            f"Explain the matching result for invoice {state['invoice_id']} "
            "to a finance analyst in at most 150 words. Use plain sentences "
            "or short bullets. State the stored ERP invoice status and the "
            "matching evaluation status separately. For each blocked line, "
            "name the problem code, explain it using the meaning given in the "
            "evidence, and give the relevant numbers. Copy numbers exactly "
            "and do not calculate new ones. The invoice total is not in the "
            "evidence, so do not state one. Use only the currency given; if "
            "it is unknown, write amounts without a currency. "
            f"{ending}"
        ),
        evaluation=state["evaluation"],
    )

    return {
        "ai_explanation": result["text"],
        "explanation_source": result["source"],
        "explanation_attempts": result["attempts"],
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
