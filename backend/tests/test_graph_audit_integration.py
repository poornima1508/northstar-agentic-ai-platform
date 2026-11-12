"""Regression tests for audit integration in finance LangGraph workflows."""

import asyncio
import unittest
from unittest.mock import patch

from backend.app.agents import finance_investigation_graph as direct
from backend.app.agents import mcp_finance_investigation_graph as mcp


class TestGraphAuditIntegration(unittest.TestCase):

    def test_direct_graph_records_audit(self):
        calls = []

        def retrieve(state):
            calls.append("retrieve")
            return {
                "evaluation": {
                    "invoice_id": state["invoice_id"],
                    "erp_invoice_status": "DRAFT",
                    "evaluation_status": "BLOCKED",
                }
            }

        def explain(state):
            calls.append("explain")
            return {
                "ai_explanation": "Human review required.",
                "model": "mock-model",
                "read_only": True,
            }

        def audit(state):
            calls.append("audit")
            self.assertEqual(state["evaluation"]["invoice_id"], "INV-10482")
            return {"audit_event_id": 101}

        with (
            patch.object(direct, "retrieve_erp_evidence", retrieve),
            patch.object(direct, "generate_ai_explanation", explain),
            patch.object(direct, "record_investigation_audit", audit),
        ):
            graph = direct.build_finance_investigation_graph()
            result = graph.invoke({"invoice_id": "INV-10482"})

        self.assertEqual(calls, ["retrieve", "explain", "audit"])
        self.assertEqual(result["audit_event_id"], 101)

    def test_mcp_graph_records_audit(self):
        calls = []

        async def retrieve(state):
            calls.append("retrieve")
            return {
                "evaluation": {
                    "invoice_id": state["invoice_id"],
                    "erp_invoice_status": "DRAFT",
                    "evaluation_status": "MATCHED",
                }
            }

        def explain(state):
            calls.append("explain")
            return {
                "ai_explanation": "No matching exceptions.",
                "model": "mock-model",
                "read_only": True,
            }

        def audit(state):
            calls.append("audit")
            self.assertEqual(state["evaluation"]["invoice_id"], "INV-10483")
            return {"audit_event_id": 102}

        async def run():
            with (
                patch.object(mcp, "retrieve_evidence_via_mcp", retrieve),
                patch.object(mcp, "generate_ai_explanation", explain),
                patch.object(mcp, "record_investigation_audit", audit),
            ):
                graph = mcp.build_mcp_finance_graph()
                return await graph.ainvoke({"invoice_id": "INV-10483"})

        result = asyncio.run(run())

        self.assertEqual(calls, ["retrieve", "explain", "audit"])
        self.assertEqual(result["audit_event_id"], 102)

    def test_direct_graph_fails_when_audit_fails(self):
        def retrieve(state):
            return {"evaluation": {"invoice_id": state["invoice_id"]}}

        def explain(state):
            return {
                "ai_explanation": "Investigation completed.",
                "model": "mock-model",
                "read_only": True,
            }

        def audit(state):
            raise RuntimeError("Audit database unavailable")

        with (
            patch.object(direct, "retrieve_erp_evidence", retrieve),
            patch.object(direct, "generate_ai_explanation", explain),
            patch.object(direct, "record_investigation_audit", audit),
        ):
            graph = direct.build_finance_investigation_graph()
            with self.assertRaisesRegex(RuntimeError, "Audit database unavailable"):
                graph.invoke({"invoice_id": "INV-10482"})

    def test_mcp_graph_fails_when_audit_fails(self):
        async def retrieve(state):
            return {"evaluation": {"invoice_id": state["invoice_id"]}}

        def explain(state):
            return {
                "ai_explanation": "Investigation completed.",
                "model": "mock-model",
                "read_only": True,
            }

        def audit(state):
            raise RuntimeError("Audit database unavailable")

        async def run():
            with (
                patch.object(mcp, "retrieve_evidence_via_mcp", retrieve),
                patch.object(mcp, "generate_ai_explanation", explain),
                patch.object(mcp, "record_investigation_audit", audit),
            ):
                graph = mcp.build_mcp_finance_graph()
                return await graph.ainvoke({"invoice_id": "INV-10482"})

        with self.assertRaisesRegex(RuntimeError, "Audit database unavailable"):
            asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
