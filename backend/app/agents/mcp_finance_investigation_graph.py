"""LangGraph finance investigation using an MCP tool."""

from typing import TypedDict

from langgraph.graph import START, END, StateGraph

from backend.app.services.finance_mcp_client import (
    fetch_invoice_evaluation,
)
from backend.app.agents.finance_investigation_graph import (
    generate_ai_explanation,
)


class MCPFinanceState(TypedDict, total=False):
    invoice_id: str
    evaluation: dict
    ai_explanation: str
    model: str
    read_only: bool


async def retrieve_evidence_via_mcp(state: MCPFinanceState) -> dict:
    """Retrieve invoice evidence through the MCP stdio server."""

    invoice_id = state["invoice_id"].strip()

    if not invoice_id:
        raise ValueError("Invoice ID must not be empty.")

    tool_result = await fetch_invoice_evaluation(invoice_id)

    return {
        "evaluation": tool_result["evaluation"],
    }


def build_mcp_finance_graph():
    """Compile the MCP-powered finance investigation graph."""

    graph = StateGraph(MCPFinanceState)

    graph.add_node(
        "retrieve_evidence_via_mcp",
        retrieve_evidence_via_mcp,
    )

    graph.add_node(
        "generate_ai_explanation",
        generate_ai_explanation,
    )

    graph.add_edge(START, "retrieve_evidence_via_mcp")
    graph.add_edge(
        "retrieve_evidence_via_mcp",
        "generate_ai_explanation",
    )
    graph.add_edge("generate_ai_explanation", END)

    return graph.compile()


mcp_finance_graph = build_mcp_finance_graph()
