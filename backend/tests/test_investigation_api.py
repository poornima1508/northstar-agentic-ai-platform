"""Security tests for the authenticated finance investigation API."""

import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.api_auth import get_current_user


ENDPOINT = "/api/v1/invoices/INV-10482/investigations"


class InvestigationAPITests(unittest.TestCase):

    def tearDown(self):
        app.dependency_overrides.clear()

    def set_user(self, roles, subject="test-user"):
        app.dependency_overrides[get_current_user] = lambda: {
            "sub": subject,
            "realm_access": {"roles": roles},
        }

    @patch(
        "backend.app.agents.multi_agent_finance_graph."
        "multi_agent_finance_graph.ainvoke",
        new_callable=AsyncMock,
    )
    def test_unauthenticated_request_rejected(self, mock_invoke):
        response = TestClient(app).post(ENDPOINT)
        self.assertEqual(response.status_code, 401)
        mock_invoke.assert_not_awaited()

    @patch(
        "backend.app.agents.multi_agent_finance_graph."
        "multi_agent_finance_graph.ainvoke",
        new_callable=AsyncMock,
    )
    def test_user_without_permission_rejected(self, mock_invoke):
        self.set_user([])

        response = TestClient(app).post(ENDPOINT)

        self.assertEqual(response.status_code, 403)
        mock_invoke.assert_not_awaited()

    @patch(
        "backend.app.agents.multi_agent_finance_graph."
        "multi_agent_finance_graph.ainvoke",
        new_callable=AsyncMock,
    )
    def test_authorized_investigation(self, mock_invoke):
        self.set_user(["finance_analyst"], "analyst-123")

        mock_invoke.return_value = {
            "invoice_id": "INV-10482",
            "evaluation": {
                "invoice_id": "INV-10482",
                "evaluation_status": "BLOCKED",
            },
            "compliance_summary": {
                "invoice_id": "INV-10482",
                "evaluation_status": "BLOCKED",
                "blocked_line_count": 1,
                "exception_types": ["PRICE_EXCEPTION"],
                "requires_human_review": True,
            },
            "ai_explanation": "Invoice requires human review.",
            "model": "qwen3",
            "read_only": True,
            "audit_event_id": 42,
        }

        response = TestClient(app).post(ENDPOINT)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["audit_event_id"], 42)
        self.assertTrue(data["read_only"])
        self.assertEqual(
            data["compliance_summary"]["blocked_line_count"], 1
        )
        self.assertEqual(
            data["compliance_summary"]["exception_types"],
            ["PRICE_EXCEPTION"],
        )
        self.assertTrue(
            data["compliance_summary"]["requires_human_review"]
        )


        mock_invoke.assert_awaited_once()

        state = mock_invoke.await_args.args[0]

        self.assertEqual(state["invoice_id"], "INV-10482")
        self.assertEqual(state["actor_id"], "analyst-123")
        self.assertEqual(state["actor_type"], "USER")
        self.assertTrue(state["request_id"])
        self.assertEqual(
            state["request_id"],
            response.headers["X-Request-ID"],
        )

    @patch(
        "backend.app.agents.multi_agent_finance_graph."
        "multi_agent_finance_graph.ainvoke",
        new_callable=AsyncMock,
    )
    def test_missing_user_identity_rejected(self, mock_invoke):
        self.set_user(["finance_analyst"], "")

        response = TestClient(app).post(ENDPOINT)

        self.assertEqual(response.status_code, 401)
        mock_invoke.assert_not_awaited()


    @patch(
        "backend.app.agents.multi_agent_finance_graph."
        "multi_agent_finance_graph.ainvoke",
        new_callable=AsyncMock,
    )
    def test_internal_error_does_not_expose_details(self, mock_invoke):
        self.set_user(["finance_analyst"], "analyst-123")

        mock_invoke.side_effect = RuntimeError(
            "Internal database password: SECRET_TEST_VALUE"
        )

        response = TestClient(
            app,
            raise_server_exceptions=False,
        ).post(ENDPOINT)

        self.assertEqual(response.status_code, 503)
        self.assertNotIn(
            "SECRET_TEST_VALUE",
            response.text,
        )
        self.assertEqual(
            response.json()["detail"],
            "Investigation service temporarily unavailable",
        )


    @patch(
        "backend.app.agents.multi_agent_finance_graph."
        "multi_agent_finance_graph.ainvoke",
        new_callable=AsyncMock,
    )
    def test_audit_database_failure_returns_safe_503(self, mock_invoke):
        self.set_user(["finance_analyst"], "analyst-123")

        mock_invoke.side_effect = RuntimeError(
            "Audit database unavailable: SECRET_DB_DETAIL"
        )

        response = TestClient(
            app,
            raise_server_exceptions=False,
        ).post(ENDPOINT)

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Investigation service temporarily unavailable",
        )
        self.assertNotIn("SECRET_DB_DETAIL", response.text)
        self.assertNotIn("audit_event_id", response.json())
        mock_invoke.assert_awaited_once()
        state = mock_invoke.await_args.args[0]
        request_id = response.headers["X-Request-ID"]
        self.assertTrue(request_id)
        self.assertEqual(state["request_id"], request_id)


if __name__ == "__main__":
    unittest.main()
