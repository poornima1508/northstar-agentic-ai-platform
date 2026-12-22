"""Read-only multi-agent finance investigation orchestration."""

from typing import TypedDict

from langgraph.graph import START, END, StateGraph
from backend.app.agents.investigation_audit_node import record_investigation_audit

from backend.app.agents.mcp_finance_investigation_graph import retrieve_evidence_via_mcp
from backend.app.agents.finance_investigation_graph import generate_ai_explanation


class MultiAgentFinanceState(TypedDict, total=False):
    invoice_id: str
    evaluation: dict
    compliance_summary: dict
    ai_explanation: str
    explanation_source: str
    explanation_attempts: list
    model: str
    read_only: bool
    actor_id: str
    actor_type: str
    request_id: str
    audit_event_id: int
    next_agent: str


async def investigation_agent(state: MultiAgentFinanceState) -> dict:
    """Retrieve deterministic invoice evidence through MCP."""
    return await retrieve_evidence_via_mcp(state)


def compliance_agent(state: MultiAgentFinanceState) -> dict:
    """Summarize deterministic matching findings without changing them."""
    evaluation = state["evaluation"]
    lines = evaluation["lines"]
    blocked_lines = [line for line in lines if line["status"] == "BLOCKED"]
    exception_types = sorted({exception for line in lines for exception in line["exceptions"]})
    return {
        "compliance_summary": {
            "invoice_id": evaluation["invoice_id"],
            "evaluation_status": evaluation["evaluation_status"],
            "blocked_line_count": len(blocked_lines),
            "exception_types": exception_types,
            "requires_human_review": evaluation["evaluation_status"] == "BLOCKED",
        }
    }


def explanation_agent(state: MultiAgentFinanceState) -> dict:
    """Generate a grounded explanation using the local LLM."""
    return generate_ai_explanation(state)


def initialize_investigation(state: MultiAgentFinanceState) -> dict:
    """Discard caller-supplied intermediate results before investigation."""
    return {
        "evaluation": None,
        "compliance_summary": None,
        "ai_explanation": None,
        "explanation_source": None,
        "explanation_attempts": None,
        "model": None,
        "read_only": None,
        "audit_event_id": None,
        "next_agent": "investigation",
    }


def supervisor_agent(state: MultiAgentFinanceState) -> dict:
    """Select the next permitted investigation stage."""
    if not isinstance(state.get("evaluation"), dict):
        next_agent = "investigation"
    elif not isinstance(state.get("compliance_summary"), dict):
        next_agent = "compliance"
    elif not isinstance(state.get("ai_explanation"), str) or not state["ai_explanation"].strip():
        next_agent = "explanation"
    else:
        next_agent = "audit"
    return {"next_agent": next_agent}


def build_multi_agent_finance_graph():
    """Compile the supervised, read-only finance investigation workflow."""
    graph = StateGraph(MultiAgentFinanceState)
    graph.add_node("initialize", initialize_investigation)
    graph.add_node("supervisor", supervisor_agent)
    graph.add_node("investigation", investigation_agent)
    graph.add_node("compliance", compliance_agent)
    graph.add_node("explanation", explanation_agent)
    graph.add_node("audit", record_investigation_audit)
    graph.add_edge(START, "initialize")
    graph.add_edge("initialize", "investigation")
    graph.add_conditional_edges(
        "supervisor",
        lambda state: state["next_agent"],
        {name: name for name in ("investigation", "compliance", "explanation", "audit")},
    )
    for name in ("investigation", "compliance", "explanation"):
        graph.add_edge(name, "supervisor")
    graph.add_edge("audit", END)
    return graph.compile()


multi_agent_finance_graph = build_multi_agent_finance_graph()
