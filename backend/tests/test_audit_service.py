import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from backend.app.services.audit_service import record_audit_event


class TestAuditService(unittest.TestCase):

    def test_empty_invoice_id_rejected(self):
        with self.assertRaises(ValueError):
            record_audit_event(
                "", "INVESTIGATION_COMPLETED",
                "finance-agent", "AI_AGENT", {}
            )

    def test_invalid_actor_type_rejected(self):
        with self.assertRaises(ValueError):
            record_audit_event(
                "INV-10482", "INVESTIGATION_COMPLETED",
                "finance-agent", "UNKNOWN", {}
            )

    def test_invalid_event_data_rejected(self):
        with self.assertRaises(ValueError):
            record_audit_event(
                "INV-10482", "INVESTIGATION_COMPLETED",
                "finance-agent", "AI_AGENT", []
            )

    def test_invalid_request_id_rejected(self):
        with self.assertRaises(ValueError):
            record_audit_event(
                "INV-10482", "INVESTIGATION_COMPLETED",
                "finance-agent", "AI_AGENT", {}, request_id=123
            )

    @patch("backend.app.services.audit_service.get_connection")
    def test_valid_event_recorded(self, mock_get_connection):
        connection = MagicMock()
        cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = connection
        connection.cursor.return_value.__enter__.return_value = cursor

        cursor.fetchone.return_value = (
            1,
            datetime(2026, 11, 12, tzinfo=timezone.utc),
        )

        result = record_audit_event(
            invoice_id="INV-10482",
            event_type="INVESTIGATION_COMPLETED",
            actor_id="finance-agent",
            actor_type="AI_AGENT",
            event_data={"evaluation_status": "BLOCKED"},
            request_id="req-001",
        )

        self.assertEqual(result["event_id"], 1)
        self.assertEqual(result["invoice_id"], "INV-10482")
        self.assertEqual(result["actor_type"], "AI_AGENT")
        self.assertEqual(result["request_id"], "req-001")

        cursor.execute.assert_called_once()
        sql, params = cursor.execute.call_args.args

        self.assertIn("INSERT INTO public.invoice_audit_events", sql)
        self.assertEqual(params[0], "INV-10482")
        self.assertEqual(params[1], "INVESTIGATION_COMPLETED")
        self.assertEqual(params[3], "AI_AGENT")
        self.assertEqual(params[4], "req-001")
        self.assertEqual(
            params[5],
            '{"evaluation_status": "BLOCKED"}',
        )


    @patch("backend.app.services.audit_service.get_connection")
    def test_database_insert_failure_propagates(self, mock_get_connection):
        connection = MagicMock()
        cursor = MagicMock()
        mock_get_connection.return_value.__enter__.return_value = connection
        connection.cursor.return_value.__enter__.return_value = cursor

        database_error = RuntimeError("Simulated audit insert failure")
        cursor.execute.side_effect = database_error

        with self.assertRaisesRegex(RuntimeError, "Simulated audit insert failure"):
            record_audit_event(
                invoice_id="INV-10482",
                event_type="INVESTIGATION_COMPLETED",
                actor_id="finance-agent",
                actor_type="AI_AGENT",
                event_data={"evaluation_status": "BLOCKED"},
                request_id="req-failure-001",
            )

        cursor.execute.assert_called_once()
        mock_get_connection.return_value.__exit__.assert_called_once()
        exit_args = mock_get_connection.return_value.__exit__.call_args.args
        self.assertIs(exit_args[0], RuntimeError)
        self.assertIs(exit_args[1], database_error)


if __name__ == "__main__":
    unittest.main()
