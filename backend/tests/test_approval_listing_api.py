"""Security tests for approval listing API."""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.api_auth import get_current_user


class ApprovalListingAPITests(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides.clear()
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def set_claims(self, subject, role):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": subject,
            "realm_access": {"roles": [role]},
        }

    def test_unauthenticated_denied(self):
        with patch("backend.app.main.list_approval_requests") as service:
            response = self.client.get("/api/v1/approvals")
            self.assertEqual(response.status_code, 401)
            service.assert_not_called()

    def test_analyst_listing(self):
        self.set_claims("analyst-123", "finance_analyst")

        with patch("backend.app.main.list_approval_requests") as service:
            service.return_value = []

            response = self.client.get("/api/v1/approvals")

            self.assertEqual(response.status_code, 200)
            service.assert_called_once_with(
                requester_id="analyst-123",
                can_approve=False,
                limit=20,
                offset=0,
            )

    def test_approver_listing(self):
        self.set_claims("manager-456", "finance_approver")

        with patch("backend.app.main.list_approval_requests") as service:
            service.return_value = []

            response = self.client.get(
                "/api/v1/approvals?limit=10&offset=5"
            )

            self.assertEqual(response.status_code, 200)
            service.assert_called_once_with(
                requester_id="manager-456",
                can_approve=True,
                limit=10,
                offset=5,
            )

    def test_unknown_role_denied(self):
        self.set_claims("unknown-789", "unknown_role")

        with patch("backend.app.main.list_approval_requests") as service:
            response = self.client.get("/api/v1/approvals")
            self.assertEqual(response.status_code, 403)
            service.assert_not_called()

    def test_missing_identity_denied(self):
        self.set_claims("", "finance_analyst")

        with patch("backend.app.main.list_approval_requests") as service:
            response = self.client.get("/api/v1/approvals")
            self.assertEqual(response.status_code, 401)
            service.assert_not_called()


if __name__ == "__main__":
    unittest.main()
