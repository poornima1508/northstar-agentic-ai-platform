"""Local MCP client for read-only finance tool calls."""

import sys

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


async def fetch_invoice_evaluation(invoice_id: str) -> dict:
    """Retrieve invoice evaluation through the MCP stdio server."""

    if not isinstance(invoice_id, str) or not invoice_id.strip():
        raise ValueError("Invoice ID must be a non-empty string.")

    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "backend.app.mcp.finance_mcp_server"],
        cwd=".",
    )

    async with Client(transport) as client:
        result = await client.call_tool(
            "evaluate_finance_invoice",
            {"invoice_id": invoice_id.strip()},
        )

        if result.is_error:
            raise RuntimeError("MCP invoice evaluation failed.")

        data = result.structured_content

        if not isinstance(data, dict):
            raise RuntimeError("MCP returned invalid structured content.")

        if "evaluation" not in data and "result" in data:
            data = data["result"]

        if not isinstance(data, dict) or "evaluation" not in data:
            raise RuntimeError("MCP response is missing invoice evaluation.")

        return data
