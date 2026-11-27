"""Security tests for the dedicated exception-review API."""

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.api_auth import get_current_user
from backend.app.security.rbac import Role


URL = "/api/v1/approvals/999/exception-review/decision"


@pytest.fixture(autouse=True)
def clear_auth_overrides():
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


def set_user(roles, subject="test-user"):
    app.dependency_overrides[get_current_user] = lambda: {
        "sub": subject,
        "realm_access": {"roles": roles},
    }


def test_unauthenticated_request_denied():
    response = TestClient(app).post(
        URL,
        json={
            "decision_status": "APPROVED",
            "reason": "Security test",
        },
    )
    assert response.status_code == 401


def test_finance_analyst_cannot_decide():
    set_user(["finance_analyst"])

    response = TestClient(app).post(
        URL,
        json={
            "decision_status": "APPROVED",
            "reason": "Security test",
        },
    )
    assert response.status_code == 403


def test_invalid_decision_status_rejected():
    set_user(["finance_approver"])

    response = TestClient(app).post(
        URL,
        json={
            "decision_status": "AUTHORIZE_PAYMENT",
            "reason": "Security test",
        },
    )
    assert response.status_code == 422


def test_authorized_approver_calls_exception_review_service():
    from unittest.mock import patch

    set_user(["finance_approver"], subject="keycloak-approver-123")

    with patch(
        "backend.app.main.decide_approval_request"
    ) as mock_decision:
        mock_decision.return_value = {
            "approval_id": 999,
            "status": "APPROVED",
        }

        response = TestClient(app).post(
            URL,
            json={
                "decision_status": "APPROVED",
                "reason": "  Reviewed invoice discrepancy  ",
            },
        )

    assert response.status_code == 200
    assert response.json()["status"] == "APPROVED"

    mock_decision.assert_called_once_with(
        approval_id=999,
        decided_by="keycloak-approver-123",
        actor_role=Role.FINANCE_APPROVER,
        decision_status="APPROVED",
        reason="Reviewed invoice discrepancy",
        request_id=response.headers["X-Request-ID"],
    )


def test_financial_authorization_denied_at_api_boundary():
    from unittest.mock import patch

    set_user(["finance_approver"], subject="keycloak-approver-123")

    with patch(
        "backend.app.main.decide_approval_request",
        side_effect=PermissionError(
            "Financial authorization is not enabled."
        ),
    ) as mock_decision:
        response = TestClient(app).post(
            URL,
            json={
                "decision_status": "APPROVED",
                "reason": "Financial authorization security test",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Approval decision is not permitted"
    )
    mock_decision.assert_called_once()


def test_separation_of_duties_violation_returns_403():
    from unittest.mock import patch

    set_user(["finance_approver"], subject="requester-123")

    with patch(
        "backend.app.main.decide_approval_request",
        side_effect=PermissionError(
            "Separation of duties violation: requester cannot approve."
        ),
    ) as mock_decision:
        response = TestClient(app).post(
            URL,
            json={
                "decision_status": "APPROVED",
                "reason": "Testing separation of duties",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Approval decision is not permitted"
    )
    mock_decision.assert_called_once_with(
        approval_id=999,
        decided_by="requester-123",
        actor_role=Role.FINANCE_APPROVER,
        decision_status="APPROVED",
        reason="Testing separation of duties",
        request_id=response.headers["X-Request-ID"],
    )


def test_invalid_approval_state_returns_409():
    from unittest.mock import patch

    set_user(["finance_approver"], subject="keycloak-approver-123")

    with patch(
        "backend.app.main.decide_approval_request",
        side_effect=ValueError("Approval request is no longer pending."),
    ) as mock_decision:
        response = TestClient(app).post(
            URL,
            json={
                "decision_status": "APPROVED",
                "reason": "Review completed",
            },
        )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Approval request is invalid or no longer pending"
    )
    mock_decision.assert_called_once()
