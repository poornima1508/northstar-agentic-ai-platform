"""Local MCP client for read-only finance tool calls."""

import os
import sys

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from backend.app.database import load_db_config



def resolve_finance_reader_credentials() -> dict:
    """Resolve the six approved MCP subprocess settings."""

    environment = os.environ.get("NORTHSTAR_ENV", "development")

    if environment not in {"development", "test", "production"}:
        raise ValueError("Unsupported NORTHSTAR_ENV environment.")

    config = load_db_config() if environment != "production" else {}

    required = (
        "DB_HOST",
        "DB_PORT",
        "FINANCE_READER_DB_USER",
        "FINANCE_READER_DB_PASSWORD",
        "FINANCE_READER_DB_NAME",
    )

    settings = {"NORTHSTAR_ENV": environment}

    for name in required:
        value = os.environ.get(name)

        if not value and environment != "production":
            value = config.get(name)

        if not value:
            raise ValueError(
                "Finance Reader MCP configuration is incomplete."
            )

        settings[name] = value

    if settings["FINANCE_READER_DB_USER"] != (
        "northstar_finance_reader_login"
    ):
        raise ValueError(
            "MCP requires the dedicated Finance Reader account."
        )

    expected_database = (
        "northstar_finance"
        if environment == "production"
        else "northstar_finance_test"
    )

    if settings["FINANCE_READER_DB_NAME"] != expected_database:
        raise ValueError(
            "MCP Finance Reader database does not match the environment."
        )

    return settings


async def fetch_invoice_evaluation(invoice_id: str) -> dict:
    """Retrieve invoice evaluation through the MCP stdio server."""

    if not isinstance(invoice_id, str) or not invoice_id.strip():
        raise ValueError("Invoice ID must be a non-empty string.")

    credentials = resolve_finance_reader_credentials()

    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "backend.app.mcp.finance_mcp_server"],
        env=credentials,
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

        evaluation = data["evaluation"]

        if not isinstance(evaluation, dict):
            raise RuntimeError("MCP returned an invalid invoice evaluation.")

        if evaluation.get("invoice_id") != invoice_id.strip():
            raise ValueError("MCP invoice ID mismatch.")
        evaluation_status = evaluation.get("evaluation_status")

        if evaluation_status not in {"MATCHED", "BLOCKED"}:
            raise ValueError("Invalid MCP evaluation status.")

        lines = evaluation.get("lines")
        line_count = evaluation.get("line_count")

        if not isinstance(lines, list):
            raise ValueError("Invalid MCP invoice lines.")

        if (
            not isinstance(line_count, int)
            or isinstance(line_count, bool)
            or line_count < 0
        ):
            raise ValueError("Invalid MCP invoice line count.")

        if line_count != len(lines):
            raise ValueError("MCP invoice line count mismatch.")

        if any(not isinstance(line, dict) for line in lines):
            raise ValueError("Invalid MCP invoice line structure.")

        allowed_line_statuses = {"MATCHED", "BLOCKED"}

        for line in lines:
            if line.get("status") not in allowed_line_statuses:
                raise ValueError("Invalid MCP invoice line status.")

            exceptions = line.get("exceptions")
            if not isinstance(exceptions, list) or any(
                not isinstance(exception, str)
                for exception in exceptions
            ):
                raise ValueError("Invalid MCP invoice line exceptions.")

        return data
