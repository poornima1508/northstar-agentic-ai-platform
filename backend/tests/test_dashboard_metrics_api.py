"""Authentication and authorization tests for dashboard metrics."""
import unittest
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.security.api_auth import (
    get_current_user,
    get_jwt_authenticator,
)
from backend.app.security.jwt_auth import AuthenticationError

DASHBOARD_URL = "/api/v1/dashboard/metrics"

class TestDashboardMetricsAPI(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides.clear()
        self.client = TestClient(app)
    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
    @patch("backend.app.main.count_blocked_invoices")
    def test_missing_token_returns_401(self, mock_count):
        response = self.client.get(DASHBOARD_URL)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.headers.get("www-authenticate"),
            "Bearer",
        )
        mock_count.assert_not_called()
    @patch("backend.app.main.count_blocked_invoices")
    def test_invalid_token_returns_401(self, mock_count):
        authenticator = Mock()
        authenticator.verify_token.side_effect = AuthenticationError(
            "Invalid token"
        )
        app.dependency_overrides[get_jwt_authenticator] = (
            lambda: authenticator
        )
        response = self.client.get(
            DASHBOARD_URL,
            headers={"Authorization": "Bearer invalid-token"},
        )
        self.assertEqual(response.status_code, 401)
        authenticator.verify_token.assert_called_once_with(
            "invalid-token"
        )
        mock_count.assert_not_called()
    @patch("backend.app.main.count_blocked_invoices")
    def test_user_without_permission_returns_403(self, mock_count):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": "unauthorized-user",
            "realm_access": {"roles": ["unknown_role"]},
        }
        response = self.client.get(DASHBOARD_URL)
        self.assertEqual(response.status_code, 403)
        mock_count.assert_not_called()
    @patch("backend.app.main.count_pending_approvals")
    @patch("backend.app.main.count_completed_investigations")
    @patch("backend.app.main.count_blocked_invoices")
    def test_authorized_analyst_returns_200(
        self, mock_count, mock_investigations, mock_pending
    ):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": "finance-analyst-001",
            "realm_access": {"roles": ["finance_analyst"]},
        }

        mock_count.return_value = 2
        mock_investigations.return_value = 5
        mock_pending.return_value = 3

        response = self.client.get(DASHBOARD_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "blocked_invoices": 2,
                "ai_investigations": 5,
                "pending_approvals": 3,
            },
        )

        mock_count.assert_called_once_with()
        mock_investigations.assert_called_once_with()
        mock_pending.assert_called_once_with(
            requester_id="finance-analyst-001",
            can_approve=False,
        )

    @patch("backend.app.main.count_pending_approvals")
    @patch("backend.app.main.count_completed_investigations")
    @patch("backend.app.main.count_blocked_invoices")
    def test_authorized_approver_returns_200(
        self, mock_count, mock_investigations, mock_pending
    ):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": "finance-approver-001",
            "realm_access": {"roles": ["finance_approver"]},
        }

        mock_count.return_value = 2
        mock_investigations.return_value = 5
        mock_pending.return_value = 4

        response = self.client.get(DASHBOARD_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "blocked_invoices": 2,
                "ai_investigations": 5,
                "pending_approvals": 4,
            },
        )

        mock_pending.assert_called_once_with(
            requester_id="finance-approver-001",
            can_approve=True,
        )


if __name__ == "__main__":
    unittest.main()
