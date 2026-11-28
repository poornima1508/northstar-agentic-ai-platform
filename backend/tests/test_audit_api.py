"""Security and functional tests for the audit history API."""

import unittest

from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.api_auth import get_current_user


ENDPOINT = "/api/v1/audit-events"


class AuditAPITests(unittest.TestCase):

    def tearDown(self):
        app.dependency_overrides.clear()

    def set_user(self, roles, subject="test-user"):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": subject,
            "realm_access": {"roles": roles},
        }

    @patch(
        "backend.app.services.audit_service.list_user_audit_events"
    )
    def test_unauthenticated_request_rejected(self, mock_list):
        response = TestClient(app).get(ENDPOINT)

        self.assertEqual(response.status_code, 401)
        mock_list.assert_not_called()

    @patch(
        "backend.app.services.audit_service.list_user_audit_events"
    )
    def test_user_without_permission_rejected(self, mock_list):
        self.set_user([])

        response = TestClient(app).get(ENDPOINT)

        self.assertEqual(response.status_code, 403)
        mock_list.assert_not_called()

    @patch(
        "backend.app.services.audit_service.list_user_audit_events"
    )
    def test_authorized_finance_analyst(self, mock_list):
        self.set_user(["finance_analyst"], "analyst-123")
        mock_list.return_value = []

        response = TestClient(app).get(ENDPOINT)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

        mock_list.assert_called_once_with(
            actor_id="analyst-123",
            invoice_id=None,
            limit=20,
            offset=0,
        )

    @patch(
        "backend.app.services.audit_service.list_user_audit_events"
    )
    def test_authorized_finance_approver(self, mock_list):
        self.set_user(["finance_approver"], "approver-123")
        mock_list.return_value = []

        response = TestClient(app).get(ENDPOINT)

        self.assertEqual(response.status_code, 200)
        mock_list.assert_called_once()

    @patch(
        "backend.app.services.audit_service.list_user_audit_events"
    )
    def test_authenticated_user_identity_missing(self, mock_list):
        self.set_user(["finance_analyst"], "")

        response = TestClient(app).get(ENDPOINT)

        self.assertEqual(response.status_code, 401)
        mock_list.assert_not_called()

    @patch(
        "backend.app.services.audit_service.list_user_audit_events"
    )
    def test_invoice_filter_and_pagination(self, mock_list):
        self.set_user(["finance_analyst"], "analyst-123")

        mock_list.return_value = [
            {
                "event_id": 42,
                "invoice_id": "INV-10482",
                "event_type": "INVESTIGATION_COMPLETED",
                "actor_id": "analyst-123",
                "actor_type": "USER",
                "request_id": "req-001",
                "event_data": {"evaluation_status": "BLOCKED"},
                "created_at": "2026-11-27T10:00:00+00:00",
            }
        ]

        response = TestClient(app).get(
            ENDPOINT,
            params={
                "invoice_id": "INV-10482",
                "limit": 10,
                "offset": 5,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(
            response.json()[0]["invoice_id"],
            "INV-10482",
        )

        mock_list.assert_called_once_with(
            actor_id="analyst-123",
            invoice_id="INV-10482",
            limit=10,
            offset=5,
        )

    @patch(
        "backend.app.services.audit_service.list_user_audit_events"
    )
    def test_invalid_limit_rejected(self, mock_list):
        self.set_user(["finance_analyst"])

        response = TestClient(app).get(
            ENDPOINT,
            params={"limit": 0},
        )

        self.assertEqual(response.status_code, 422)
        mock_list.assert_not_called()

    @patch(
        "backend.app.services.audit_service.list_user_audit_events"
    )
    def test_invalid_offset_rejected(self, mock_list):
        self.set_user(["finance_analyst"])

        response = TestClient(app).get(
            ENDPOINT,
            params={"offset": -1},
        )

        self.assertEqual(response.status_code, 422)
        mock_list.assert_not_called()

    @patch(
        "backend.app.services.audit_service.list_user_audit_events"
    )
    def test_empty_invoice_filter_rejected(self, mock_list):
        self.set_user(["finance_analyst"])

        response = TestClient(app).get(
            ENDPOINT,
            params={"invoice_id": "   "},
        )

        self.assertEqual(response.status_code, 422)
        mock_list.assert_not_called()


if __name__ == "__main__":
    unittest.main()
