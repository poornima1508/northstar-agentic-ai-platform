"""Opt-in live MCP integration test against the Northstar test database."""

import asyncio
import os

import pytest

from backend.app.services.finance_mcp_client import fetch_invoice_evaluation


@pytest.mark.skipif(
    os.environ.get("NORTHSTAR_RUN_LIVE_MCP_TESTS") != "1",
    reason="Live MCP integration tests are opt-in.",
)
def test_existing_invoice_evaluation_through_mcp():
    if os.environ.get("NORTHSTAR_ENV") != "test":
        pytest.fail("Live MCP test requires NORTHSTAR_ENV=test.")

    if os.environ.get("FINANCE_READER_DB_NAME") != "northstar_finance_test":
        pytest.fail("Live MCP test requires the dedicated test database.")

    if os.environ.get("FINANCE_READER_DB_USER") != "northstar_finance_reader_login":
        pytest.fail("Live MCP test requires the restricted Finance Reader login.")

    if not os.environ.get("FINANCE_READER_DB_PASSWORD"):
        pytest.fail("Live MCP test requires Finance Reader credentials.")

    async def run():
        return await asyncio.wait_for(
            fetch_invoice_evaluation("INV-10482"),
            timeout=30,
        )

    result = asyncio.run(run())

    assert result["invoice_id"] == "INV-10482"
    assert result["read_only"] is True
    assert isinstance(result["evaluation"], dict)

    evaluation = result["evaluation"]

    assert evaluation["invoice_id"] == "INV-10482"
    assert evaluation["evaluation_status"] == "BLOCKED"
    assert evaluation["line_count"] == 2
    assert isinstance(evaluation["lines"], list)

    exceptions = {
        line["invoice_line_id"]: line["exceptions"]
        for line in evaluation["lines"]
    }

    assert exceptions["IL-LIVE-TEST-001"] == ["PRICE_EXCEPTION"]
    assert exceptions["IL-LIVE-TEST-002"] == ["RECEIPT_SHORTAGE"]
