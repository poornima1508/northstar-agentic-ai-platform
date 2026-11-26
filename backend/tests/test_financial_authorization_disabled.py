"""Verify financial authorization remains disabled."""

import unittest
from unittest.mock import MagicMock, patch

from backend.app.services.approval_service import decide_approval_request


class FinancialAuthorizationDisabledTests(unittest.TestCase):

    def test_financial_authorization_cannot_be_approved(self):
        self.check_financial_authorization_disabled("APPROVED")

    def test_financial_authorization_cannot_be_rejected(self):
        self.check_financial_authorization_disabled("REJECTED")

    def check_financial_authorization_disabled(self, decision_status):
        cursor = MagicMock()
        cursor.fetchone.return_value = (
            99,
            "INV-10482",
            "AUTHORIZE_PAYMENT",
            "requester-123",
            "PENDING_APPROVAL",
            "FINANCIAL_AUTHORIZATION",
        )

        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor

        connection_context = MagicMock()
        connection_context.__enter__.return_value = connection

        with (
            patch(
                "backend.app.services.approval_service.get_connection",
                return_value=connection_context,
            ),
            patch(
                "backend.app.services.approval_service."
                "insert_audit_event_in_transaction"
            ) as audit,
        ):
            with self.assertRaisesRegex(
                PermissionError,
                "Financial authorization is not enabled",
            ):
                decide_approval_request(
                    approval_id=99,
                    decided_by="approver-456",
                    actor_role="finance_approver",
                    decision_status=decision_status,
                    reason="Testing financial authorization restriction.",
                )

            self.assertEqual(cursor.execute.call_count, 1)
            audit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
