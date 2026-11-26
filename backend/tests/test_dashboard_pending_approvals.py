"""Tests for role-scoped pending approval dashboard counts."""

from unittest.mock import MagicMock, patch

import pytest

from backend.app.services.dashboard_metrics_service import (
    count_pending_approvals,
)


@pytest.mark.parametrize(
    "can_approve, expected_operator",
    [
        (False, "requested_by = %s"),
        (True, "requested_by <> %s"),
    ],
)
@pytest.mark.parametrize("count", [0, 3])
def test_pending_approval_count_by_role(
    can_approve, expected_operator, count
):
    connection = MagicMock()

    cursor = (
        connection.__enter__.return_value
        .cursor.return_value.__enter__.return_value
    )

    cursor.fetchone.return_value = (count,)

    with patch(
        "backend.app.services.dashboard_metrics_service.get_connection",
        return_value=connection,
    ):
        result = count_pending_approvals(
            requester_id="finance-user-001",
            can_approve=can_approve,
        )

    assert result == count

    cursor.execute.assert_called_once()
    sql, parameters = cursor.execute.call_args.args

    assert "SELECT COUNT(*)" in sql
    assert "public.invoice_approval_requests" in sql
    assert "status = %s" in sql
    assert expected_operator in sql
    assert parameters == (
        "PENDING_APPROVAL",
        "finance-user-001",
    )


@pytest.mark.parametrize("requester_id", ["", "   ", None])
def test_invalid_requester_identity(requester_id):
    with patch(
        "backend.app.services.dashboard_metrics_service.get_connection"
    ) as mock_connection:
        with pytest.raises(ValueError, match="identity is required"):
            count_pending_approvals(requester_id, False)

    mock_connection.assert_not_called()


def test_invalid_approval_permission():
    with pytest.raises(ValueError, match="must be a boolean"):
        count_pending_approvals("finance-user-001", "yes")


def test_missing_database_result():
    connection = MagicMock()

    cursor = (
        connection.__enter__.return_value
        .cursor.return_value.__enter__.return_value
    )

    cursor.fetchone.return_value = None

    with patch(
        "backend.app.services.dashboard_metrics_service.get_connection",
        return_value=connection,
    ):
        with pytest.raises(RuntimeError, match="returned no result"):
            count_pending_approvals("finance-user-001", False)


def test_database_failure_propagates():
    with patch(
        "backend.app.services.dashboard_metrics_service.get_connection",
        side_effect=RuntimeError("Database unavailable"),
    ):
        with pytest.raises(RuntimeError, match="Database unavailable"):
            count_pending_approvals("finance-user-001", True)
