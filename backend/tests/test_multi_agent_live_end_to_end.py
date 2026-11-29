"""Opt-in live end-to-end test for Northstar Finance Intelligence."""

import asyncio
import os
import uuid

import pytest

from backend.app.database import get_connection
from backend.app.services.finance_mcp_client import (
    resolve_finance_reader_credentials,
)


TEST_DATABASE = "northstar_finance_test"
API_ACCOUNT = "northstar_api_login"
READER_ACCOUNT = "northstar_finance_reader_login"
INVOICE_ID = "INV-10482"


@pytest.mark.integration
@pytest.mark.skipif(
    os.environ.get("NORTHSTAR_RUN_LIVE_GRAPH_TESTS") != "1",
    reason="Live multi-agent integration tests are opt-in.",
)
def test_live_multi_agent_investigation_and_audit():
    """Exercise real MCP, LangGraph, Ollama, and PostgreSQL audit."""

    if (
        os.environ.get("DB_HOST") != "127.0.0.1"
        or os.environ.get("DB_PORT") != "5434"
    ):
        raise RuntimeError(
            "Live test requires isolated API database endpoint."
        )

    assert os.environ.get("NORTHSTAR_ENV") == "test"
    assert os.environ.get("DB_NAME") == TEST_DATABASE
    assert os.environ.get("DB_USER") == API_ACCOUNT
    assert os.environ.get("DB_PASSWORD")

    reader = resolve_finance_reader_credentials()

    assert reader["NORTHSTAR_ENV"] == "test"
    assert reader["FINANCE_READER_DB_NAME"] == TEST_DATABASE
    assert reader["FINANCE_READER_DB_USER"] == READER_ACCOUNT

    if (
        reader["DB_HOST"] != "127.0.0.1"
        or str(reader["DB_PORT"]) != "5434"
    ):
        raise RuntimeError(
            "Live test requires isolated Finance Reader endpoint."
        )

    # Verify the actual audit-writing database identity.
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_database(), session_user"
            )
            assert cursor.fetchone() == (
                TEST_DATABASE,
                API_ACCOUNT,
            )

    # Verify the Finance Reader's actual database identity.
    import psycopg

    with psycopg.connect(
        host=reader["DB_HOST"],
        port=reader["DB_PORT"],
        dbname=reader["FINANCE_READER_DB_NAME"],
        user=reader["FINANCE_READER_DB_USER"],
        password=reader["FINANCE_READER_DB_PASSWORD"],
        connect_timeout=5,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_database(), session_user"
            )
            assert cursor.fetchone() == (
                TEST_DATABASE,
                READER_ACCOUNT,
            )

    # Import after verifying the database environment.
    from backend.app.agents.multi_agent_finance_graph import (
        multi_agent_finance_graph,
    )

    request_id = str(uuid.uuid4())
    actor_id = "northstar-live-regression-test"

    result = asyncio.run(
        asyncio.wait_for(
            multi_agent_finance_graph.ainvoke(
                {
                    "invoice_id": INVOICE_ID,
                    "actor_id": actor_id,
                    "actor_type": "AI_AGENT",
                    "request_id": request_id,
                }
            ),
            timeout=180,
        )
    )

    assert result["invoice_id"] == INVOICE_ID
    assert result["evaluation"]["invoice_id"] == INVOICE_ID
    assert result["evaluation"]["evaluation_status"] == "BLOCKED"
    assert result["compliance_summary"]["blocked_line_count"] == 2
    assert result["compliance_summary"]["requires_human_review"] is True
    assert result["read_only"] is True
    assert isinstance(result["ai_explanation"], str)
    assert result["ai_explanation"].strip()
    assert result["model"]

    event_id = result["audit_event_id"]
    assert event_id is not None

    # Independently verify the committed audit using the test DB helper.
    # The restricted API account intentionally lacks direct audit SELECT.
    from backend.tests.helpers.rollback_connection import (
        RollbackOnlyConnection,
    )

    with RollbackOnlyConnection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_database(), session_user"
            )
            assert cursor.fetchone()[0] == TEST_DATABASE

            cursor.execute(
                """
                SELECT invoice_id, event_type, actor_id,
                       actor_type, request_id, event_data
                FROM public.invoice_audit_events
                WHERE event_id = %s
                """,
                (event_id,),
            )
            event = cursor.fetchone()

    assert event is not None
    assert event[0] == INVOICE_ID
    assert event[1] == "INVESTIGATION_COMPLETED"
    assert event[2] == actor_id
    assert event[3] == "AI_AGENT"
    assert str(event[4]) == request_id
    assert event[5]["evaluation_status"] == "BLOCKED"
    assert event[5]["read_only"] is True
