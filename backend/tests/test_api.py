import uuid
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.security.api_auth import get_current_user


class TestFinanceAPI(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": "finance-test-user",
            "realm_access": {"roles": ["finance_analyst"]},
        }
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()

    def test_health_endpoint(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "healthy")

    @patch("backend.app.main.evaluate_invoice")
    def test_invoice_evaluation(self, mock_evaluate):
        mock_evaluate.return_value = {
            "invoice_id": "INV-10482",
            "evaluation_status": "BLOCKED",
            "line_count": 2,
            "lines": [],
        }

        response = self.client.get(
            "/api/v1/invoices/INV-10482/evaluation"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["evaluation_status"],
            "BLOCKED",
        )
        mock_evaluate.assert_called_once_with("INV-10482")

    @patch("backend.app.main.evaluate_invoice")
    def test_unknown_invoice(self, mock_evaluate):
        mock_evaluate.side_effect = ValueError(
            "Invoice not found"
        )

        response = self.client.get(
            "/api/v1/invoices/INV-DOES-NOT-EXIST/evaluation"
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.json()["detail"],
            "Invoice not found or has no matching lines",
        )

    @patch("backend.app.main.get_connection")
    def test_readiness_success(self, mock_connection):
        response = self.client.get("/ready")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "status": "ready",
                "database": "connected",
            },
        )
        mock_connection.assert_called_once()

    @patch("backend.app.main.get_connection")
    def test_readiness_database_failure(self, mock_connection):
        mock_connection.side_effect = ConnectionError(
            "Simulated database failure"
        )

        response = self.client.get("/ready")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Database unavailable",
        )
    def test_request_id_header(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)

        request_id = response.headers.get("X-Request-ID")

        self.assertIsNotNone(request_id)

        parsed_id = uuid.UUID(request_id)

        self.assertEqual(parsed_id.version, 4)

if __name__ == "__main__":
    unittest.main()
