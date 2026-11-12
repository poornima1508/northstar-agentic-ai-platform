"""Local MCP server for Northstar Finance Intelligence."""

from fastmcp import FastMCP

from backend.app.tools.invoice_tools import (
    get_invoice_evaluation,
)


mcp = FastMCP(
    name="Northstar Finance Intelligence"
)


@mcp.tool()
def evaluate_finance_invoice(invoice_id: str) -> dict:
    """Retrieve read-only ERP invoice matching evidence.

    Args:
        invoice_id: Invoice identifier such as INV-10482.

    Returns:
        Structured invoice evaluation with matching exceptions.
    """
    return get_invoice_evaluation(invoice_id)


if __name__ == "__main__":
    mcp.run(transport="stdio")
