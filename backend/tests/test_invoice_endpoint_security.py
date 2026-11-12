"""Security tests for the real invoice evaluation endpoint."""

import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.api_auth import (
    get_current_user,
    get_jwt_authenticator,
)
from backend.app.security.jwt_auth import AuthenticationError


INVOICE_URL = "/api/v1/invoices/INV-10482/evaluation"


class TestInvoiceEndpointSecurity(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides.clear()
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()

    def test_missing_token_returns_401(self):
        response = self.client.get(INVOICE_URL)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.headers.get("www-authenticate"),
            "Bearer",
        )

    def test_invalid_token_returns_401(self):
        authenticator = Mock()
        authenticator.verify_token.side_effect = (
            AuthenticationError("Invalid token")
        )

        app.dependency_overrides[get_jwt_authenticator] = (
            lambda: authenticator
        )

        response = self.client.get(
            INVOICE_URL,
            headers={"Authorization": "Bearer invalid-token"},
        )

        self.assertEqual(response.status_code, 401)
        authenticator.verify_token.assert_called_once_with(
            "invalid-token"
        )

    def test_user_without_permission_returns_403(self):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": "unauthorized-user",
            "realm_access": {"roles": ["unknown_role"]},
        }

        response = self.client.get(INVOICE_URL)

        self.assertEqual(response.status_code, 403)

    @patch("backend.app.main.evaluate_invoice")
    def test_authorized_analyst_returns_200(self, mock_evaluate):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": "finance-analyst-001",
            "realm_access": {"roles": ["finance_analyst"]},
        }

        mock_evaluate.return_value = {
            "invoice_id": "INV-10482",
            "evaluation_status": "BLOCKED",
            "line_count": 2,
            "lines": [],
        }

        response = self.client.get(INVOICE_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["evaluation_status"],
            "BLOCKED",
        )
        mock_evaluate.assert_called_once_with("INV-10482")

    @patch("backend.app.main.evaluate_invoice")
    def test_authorized_unknown_invoice_returns_404(
        self, mock_evaluate
    ):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": "finance-analyst-001",
            "realm_access": {"roles": ["finance_analyst"]},
        }

        mock_evaluate.side_effect = ValueError(
            "Invoice not found"
        )

        response = self.client.get(
            "/api/v1/invoices/INV-DOES-NOT-EXIST/evaluation"
        )

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
