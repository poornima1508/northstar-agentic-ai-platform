"""Security regression tests for the human approval API."""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.api_auth import get_current_user


class ApprovalAPITests(unittest.TestCase):

    def tearDown(self):
        app.dependency_overrides.clear()

    def set_user(self, roles, subject="test-user"):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": subject,
            "realm_access": {"roles": roles},
        }

    def test_missing_authentication(self):
        with patch("backend.app.main.decide_approval_request") as service:
            response = TestClient(app).post(
                "/api/v1/approvals/4/decision",
                json={
                    "decision_status": "APPROVED",
                    "reason": "Testing authentication.",
                },
            )
            self.assertEqual(response.status_code, 401)
            service.assert_not_called()

    def test_analyst_cannot_approve(self):
        self.set_user(["finance_analyst"])

        with patch("backend.app.main.decide_approval_request") as service:
            response = TestClient(app).post(
                "/api/v1/approvals/4/decision",
                json={
                    "decision_status": "APPROVED",
                    "reason": "Testing authorization.",
                },
            )
            self.assertEqual(response.status_code, 403)
            service.assert_not_called()

    def test_approver_uses_verified_identity(self):
        self.set_user(["finance_approver"], "keycloak-user-123")

        with patch("backend.app.main.decide_approval_request") as service:
            service.return_value = {
                "approval_id": 4,
                "invoice_id": "INV-10482",
                "status": "APPROVED",
                "decided_by": "keycloak-user-123",
            }

            response = TestClient(app).post(
                "/api/v1/approvals/4/decision",
                json={
                    "decision_status": "APPROVED",
                    "reason": "Evidence reviewed.",
                },
            )

            self.assertEqual(response.status_code, 200)

            service.assert_called_once_with(
                approval_id=4,
                decided_by="keycloak-user-123",
                actor_role="finance_approver",
                decision_status="APPROVED",
                reason="Evidence reviewed.",
            )

    def test_invalid_request_rejected(self):
        self.set_user(["finance_approver"])

        with patch("backend.app.main.decide_approval_request") as service:
            response = TestClient(app).post(
                "/api/v1/approvals/4/decision",
                json={
                    "decision_status": "APPROVED",
                    "reason": "Valid reason.",
                    "decided_by": "forged-user",
                },
            )
            self.assertEqual(response.status_code, 422)
            service.assert_not_called()

    def test_missing_identity_rejected(self):
        self.set_user(["finance_approver"], subject=None)

        with patch("backend.app.main.decide_approval_request") as service:
            response = TestClient(app).post(
                "/api/v1/approvals/4/decision",
                json={
                    "decision_status": "APPROVED",
                    "reason": "Testing missing identity.",
                },
            )
            self.assertEqual(response.status_code, 401)
            service.assert_not_called()

    def test_duplicate_decision_returns_conflict(self):
        self.set_user(["finance_approver"])

        with patch(
            "backend.app.main.decide_approval_request",
            side_effect=ValueError("Approval request is not pending."),
        ):
            response = TestClient(app).post(
                "/api/v1/approvals/4/decision",
                json={
                    "decision_status": "APPROVED",
                    "reason": "Testing duplicate decision.",
                },
            )
            self.assertEqual(response.status_code, 409)


if __name__ == "__main__":
    unittest.main()
