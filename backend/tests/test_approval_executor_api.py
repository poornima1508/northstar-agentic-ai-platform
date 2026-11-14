"""Security regression tests for the dedicated approval executor."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app.approval_executor import app
from backend.app.security.api_auth import get_current_user


@pytest.fixture(autouse=True)
def clear_auth_overrides():
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


def set_user(roles, subject="verified-approver-123"):
    app.dependency_overrides[get_current_user] = lambda: {
        "sub": subject,
        "realm_access": {"roles": roles},
    }


def post_decision(extra=None):
    payload = {
        "decision_status": "APPROVED",
        "reason": "Evidence reviewed",
    }
    if extra:
        payload.update(extra)

    return TestClient(app).post(
        "/approval-executor/decisions/4",
        json=payload,
    )


def test_missing_authentication_rejected():
    with patch(
        "backend.app.approval_executor.execute_approval_decision"
    ) as service:
        response = post_decision()

        assert response.status_code == 401
        service.assert_not_called()


def test_finance_analyst_cannot_approve():
    set_user(["finance_analyst"])

    with patch(
        "backend.app.approval_executor.execute_approval_decision"
    ) as service:
        response = post_decision()

        assert response.status_code == 403
        service.assert_not_called()


def test_verified_approver_identity_used():
    set_user(["finance_approver"])

    with patch(
        "backend.app.approval_executor.execute_approval_decision"
    ) as service:
        service.return_value = {
            "approval_id": 4,
            "status": "APPROVED",
            "decided_by": "verified-approver-123",
        }

        response = post_decision()

        assert response.status_code == 200

        service.assert_called_once_with(
            approval_id=4,
            approver_id="verified-approver-123",
            decision_status="APPROVED",
            reason="Evidence reviewed",
        )


def test_forged_approver_identity_rejected():
    set_user(["finance_approver"])

    with patch(
        "backend.app.approval_executor.execute_approval_decision"
    ) as service:
        response = post_decision({
            "approver_id": "forged-attacker-999",
        })

        assert response.status_code == 422
        assert any(
            error["type"] == "extra_forbidden"
            for error in response.json()["detail"]
        )
        service.assert_not_called()


def test_valid_approval_request_accepted():
    set_user(["finance_approver"], "authorized-user-456")

    with patch(
        "backend.app.approval_executor.execute_approval_decision"
    ) as service:
        service.return_value = {
            "approval_id": 4,
            "status": "APPROVED",
            "decided_by": "authorized-user-456",
        }

        response = post_decision()

        assert response.status_code == 200
        assert response.json()["status"] == "APPROVED"

        service.assert_called_once_with(
            approval_id=4,
            approver_id="authorized-user-456",
            decision_status="APPROVED",
            reason="Evidence reviewed",
        )


def test_missing_approver_identity_rejected():
    set_user(["finance_approver"], subject=None)

    with patch(
        "backend.app.approval_executor.execute_approval_decision"
    ) as service:
        response = post_decision()

        assert response.status_code == 401
        assert response.json()["detail"] == (
            "Authenticated user identity is missing"
        )
        service.assert_not_called()


def test_invalid_decision_error_returns_400():
    set_user(["finance_approver"])

    with patch(
        "backend.app.approval_executor.execute_approval_decision",
        side_effect=ValueError("Invalid approval decision status."),
    ) as service:
        response = TestClient(app).post(
            "/approval-executor/decisions/4",
            json={
                "decision_status": "CANCELLED",
                "reason": "Testing invalid decision rejection",
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == (
            "Invalid approval decision status."
        )

        service.assert_called_once_with(
            approval_id=4,
            approver_id="verified-approver-123",
            decision_status="CANCELLED",
            reason="Testing invalid decision rejection",
        )


def test_real_service_rejects_invalid_decision_before_database():
    from backend.app.services.approval_executor_service import (
        execute_approval_decision,
    )

    with patch(
        "backend.app.services.approval_executor_service.get_approval_connection"
    ) as database_connection:

        with pytest.raises(ValueError, match="CANCELLED"):
            execute_approval_decision(
                approval_id=4,
                approver_id="verified-finance-approver-123",
                decision_status="CANCELLED",
                reason="Testing real decision validation",
            )

        database_connection.assert_not_called()
