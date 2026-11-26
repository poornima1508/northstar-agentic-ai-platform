"""Regression tests for approval separation of duties."""

import unittest
from unittest.mock import MagicMock, patch

from backend.app.services.approval_service import decide_approval_request


class ApprovalSeparationOfDutiesTests(unittest.TestCase):

    def check_self_decision_denied(self, decision_status):
        requester = "same-keycloak-user-id"

        cursor = MagicMock()
        cursor.fetchone.return_value = (
            99,
            "INV-10482",
            "REVIEW_EXCEPTION",
            requester,
            "PENDING_APPROVAL",
            "EXCEPTION_REVIEW",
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
                "Separation of duties violation",
            ):
                decide_approval_request(
                    approval_id=99,
                    decided_by=requester,
                    actor_role="finance_approver",
                    decision_status=decision_status,
                    reason="Testing separation of duties.",
                )

            self.assertEqual(cursor.execute.call_count, 1)
            self.assertIn(
                "FOR UPDATE",
                cursor.execute.call_args.args[0],
            )
            audit.assert_not_called()

    def test_requester_cannot_approve(self):
        self.check_self_decision_denied("APPROVED")

    def test_requester_cannot_reject(self):
        self.check_self_decision_denied("REJECTED")


if __name__ == "__main__":
    unittest.main()
