"""Unit tests for the shared investigation audit node."""

import unittest
from unittest.mock import patch

from backend.app.agents.investigation_audit_node import (
    record_investigation_audit,
)


class TestInvestigationAuditNode(unittest.TestCase):

    def setUp(self):
        self.state = {
            "invoice_id": "INV-10482",
            "evaluation": {
                "invoice_id": "INV-10482",
                "erp_invoice_status": "DRAFT",
                "evaluation_status": "BLOCKED",
            },
            "ai_explanation": "Invoice requires human review.",
            "model": "qwen3:4b-q4_K_M",
            "read_only": True,
            "actor_id": "northstar-finance-agent",
            "request_id": "req-test-001",
        }

    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    def test_successful_audit(self, mock_record):
        mock_record.return_value = {"event_id": 42}

        result = record_investigation_audit(self.state)

        self.assertEqual(result["audit_event_id"], 42)
        mock_record.assert_called_once()

        kwargs = mock_record.call_args.kwargs

        self.assertEqual(kwargs["invoice_id"], "INV-10482")
        self.assertEqual(kwargs["event_type"], "INVESTIGATION_COMPLETED")
        self.assertEqual(kwargs["actor_type"], "AI_AGENT")
        self.assertEqual(kwargs["request_id"], "req-test-001")

        self.assertEqual(
            kwargs["event_data"]["erp_invoice_status"],
            "DRAFT",
        )
        self.assertEqual(
            kwargs["event_data"]["evaluation_status"],
            "BLOCKED",
        )

        self.assertEqual(
            kwargs["event_data"]["model"],
            "qwen3:4b-q4_K_M",
        )
        self.assertIs(kwargs["event_data"]["read_only"], True)

    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    def test_missing_explanation_rejected(self, mock_record):
        self.state["ai_explanation"] = ""

        with self.assertRaises(ValueError):
            record_investigation_audit(self.state)

        mock_record.assert_not_called()

    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    def test_invoice_mismatch_rejected(self, mock_record):
        self.state["evaluation"]["invoice_id"] = "INV-99999"

        with self.assertRaises(ValueError):
            record_investigation_audit(self.state)

        mock_record.assert_not_called()

    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    def test_database_failure_propagates(self, mock_record):
        mock_record.side_effect = RuntimeError("Database unavailable")

        with self.assertRaises(RuntimeError):
            record_investigation_audit(self.state)


    @patch(
        "backend.app.agents.investigation_audit_node.record_audit_event"
    )
    def test_authenticated_user_attribution(self, mock_record):
        self.state["actor_id"] = "keycloak-user-123"
        self.state["actor_type"] = "USER"

        mock_record.return_value = {"event_id": 105}

        result = record_investigation_audit(self.state)

        self.assertEqual(result["audit_event_id"], 105)

        kwargs = mock_record.call_args.kwargs

        self.assertEqual(kwargs["actor_id"], "keycloak-user-123")
        self.assertEqual(kwargs["actor_type"], "USER")
        self.assertEqual(kwargs["request_id"], "req-test-001")
        self.assertEqual(
            kwargs["event_data"]["model"],
            "qwen3:4b-q4_K_M",
        )


if __name__ == "__main__":
    unittest.main()
