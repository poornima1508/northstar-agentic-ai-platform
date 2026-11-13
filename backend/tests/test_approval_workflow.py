"""Tests for human-in-the-loop approval validation."""

import unittest

from backend.app.services.approval_workflow import (
    ApprovalDecision,
    ApprovalRequest,
    ApprovalStatus,
    validate_approval_decision,
)


class TestApprovalWorkflow(unittest.TestCase):

    def setUp(self):
        self.request = ApprovalRequest(
            request_id="APR-001",
            invoice_id="INV-10482",
            proposed_action="REVIEW_PRICE_EXCEPTION",
            requested_by="finance_ai_agent",
        )

        self.decision = ApprovalDecision(
            request_id="APR-001",
            decided_by="finance.approver1",
            status=ApprovalStatus.APPROVED,
            reason="Reviewed invoice evidence.",
        )

    def test_finance_approver_can_approve(self):
        validate_approval_decision(
            self.request,
            self.decision,
            "finance_approver",
        )

    def test_finance_analyst_cannot_approve(self):
        with self.assertRaises(PermissionError):
            validate_approval_decision(
                self.request,
                self.decision,
                "finance_analyst",
            )

    def test_finance_admin_cannot_approve(self):
        with self.assertRaises(PermissionError):
            validate_approval_decision(
                self.request,
                self.decision,
                "finance_admin",
            )

    def test_completed_request_cannot_be_approved_again(self):
        completed_request = ApprovalRequest(
            request_id="APR-001",
            invoice_id="INV-10482",
            proposed_action="REVIEW_PRICE_EXCEPTION",
            requested_by="finance_ai_agent",
            status=ApprovalStatus.APPROVED,
        )

        with self.assertRaises(ValueError):
            validate_approval_decision(
                completed_request,
                self.decision,
                "finance_approver",
            )


if __name__ == "__main__":
    unittest.main()
