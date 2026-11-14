"""Security regression tests for isolated approval API routes."""

import unittest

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

    def test_legacy_decision_route_unavailable_without_authentication(self):
        response = TestClient(app).post(
            "/api/v1/approvals/4/decision",
            json={
                "decision_status": "APPROVED",
                "reason": "Security regression test",
            },
        )
        self.assertEqual(response.status_code, 404)

    def test_legacy_decision_route_unavailable_to_analyst(self):
        self.set_user(["finance_analyst"])

        response = TestClient(app).post(
            "/api/v1/approvals/4/decision",
            json={
                "decision_status": "APPROVED",
                "reason": "Security regression test",
            },
        )
        self.assertEqual(response.status_code, 404)

    def test_legacy_decision_route_unavailable_to_approver(self):
        self.set_user(["finance_approver"], "keycloak-user-123")

        response = TestClient(app).post(
            "/api/v1/approvals/4/decision",
            json={
                "decision_status": "APPROVED",
                "reason": "Security regression test",
            },
        )
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
