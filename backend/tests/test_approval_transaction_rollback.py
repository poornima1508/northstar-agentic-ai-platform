"""Regression test for approval decision rollback."""

import unittest
from unittest.mock import MagicMock, patch

from backend.app.services.approval_service import (
    decide_approval_request,
)


class ApprovalTransactionRollbackTests(unittest.TestCase):

    def test_decision_rolls_back_when_audit_fails(self):
        cursor = MagicMock()

        cursor.fetchone.side_effect = [
            (
                99,
                "INV-10482",
                "REVIEW_EXCEPTION",
                "requester-123",
                "PENDING_APPROVAL",
                "EXCEPTION_REVIEW",
            ),
            (
                99,
                "INV-10482",
                "APPROVED",
                "approver-456",
            ),
        ]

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
                "insert_audit_event_in_transaction",
                side_effect=RuntimeError("Simulated audit failure"),
            ),
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Simulated audit failure",
            ):
                decide_approval_request(
                    approval_id=99,
                    decided_by="approver-456",
                    actor_role="finance_approver",
                    decision_status="APPROVED",
                    reason="Testing rollback.",
                )

            connection_context.__exit__.assert_called_once()

            exit_args = connection_context.__exit__.call_args.args

            self.assertIs(exit_args[0], RuntimeError)


if __name__ == "__main__":
    unittest.main()
