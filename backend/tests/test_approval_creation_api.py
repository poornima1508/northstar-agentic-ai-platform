"""Security regression tests for approval request creation."""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.api_auth import get_current_user


class ApprovalCreationAPITests(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides.clear()
        self.client = TestClient(app)
        self.payload = {
            "invoice_id": "INV-10482",
            "proposed_action": "REVIEW_PRICE_EXCEPTION",
        }

    def tearDown(self):
        app.dependency_overrides.clear()

    def set_claims(self, claims):
        app.dependency_overrides[get_current_user] = (
            lambda: claims
        )

    def test_unauthenticated_request_denied(self):
        with patch(
            "backend.app.main.create_approval_request"
        ) as service:
            response = self.client.post(
                "/api/v1/approvals",
                json=self.payload,
            )

            self.assertEqual(response.status_code, 401)
            service.assert_not_called()

    def test_analyst_can_create_request(self):
        self.set_claims({
            "sub": "keycloak-analyst-123",
            "realm_access": {
                "roles": ["finance_analyst"],
            },
        })

        with patch(
            "backend.app.main.evaluate_invoice",
            return_value={"evaluation_status": "BLOCKED"},
        ), patch(
            "backend.app.main.create_approval_request"
        ) as service:
            service.return_value = {
                "approval_id": 100,
                "invoice_id": "INV-10482",
                "status": "PENDING_APPROVAL",
            }

            response = self.client.post(
                "/api/v1/approvals",
                json=self.payload,
            )

            self.assertEqual(response.status_code, 201)
            service.assert_called_once_with(
                invoice_id="INV-10482",
                proposed_action="REVIEW_PRICE_EXCEPTION",
                requested_by="keycloak-analyst-123",
                request_id=response.headers["X-Request-ID"],
            )

    def test_forged_requester_rejected(self):
        self.set_claims({
            "sub": "keycloak-analyst-123",
            "realm_access": {
                "roles": ["finance_analyst"],
            },
        })

        with patch(
            "backend.app.main.create_approval_request"
        ) as service:
            response = self.client.post(
                "/api/v1/approvals",
                json={
                    **self.payload,
                    "requested_by": "another-user",
                },
            )

            self.assertEqual(response.status_code, 422)
            service.assert_not_called()

    def test_missing_identity_rejected(self):
        self.set_claims({
            "realm_access": {
                "roles": ["finance_analyst"],
            },
        })

        with patch(
            "backend.app.main.create_approval_request"
        ) as service:
            response = self.client.post(
                "/api/v1/approvals",
                json=self.payload,
            )

            self.assertEqual(response.status_code, 401)
            service.assert_not_called()

    def test_unrecognized_role_rejected(self):
        self.set_claims({
            "sub": "unknown-user",
            "realm_access": {
                "roles": ["unknown_role"],
            },
        })

        with patch(
            "backend.app.main.create_approval_request"
        ) as service:
            response = self.client.post(
                "/api/v1/approvals",
                json=self.payload,
            )

            self.assertEqual(response.status_code, 403)
            service.assert_not_called()


if __name__ == "__main__":
    unittest.main()
