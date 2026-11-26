"""Regression test: financial authorization remains disabled."""

from unittest.mock import MagicMock, patch

import pytest

from backend.app.services.approval_service import (
    decide_approval_request,
)


def test_financial_authorization_cannot_be_decided():
    connection = MagicMock()
    cursor = (
        connection.__enter__.return_value
        .cursor.return_value.__enter__.return_value
    )

    cursor.fetchone.return_value = (
        999,
        "INV-10483",
        "Authorize invoice",
        "finance.analyst1",
        "PENDING_APPROVAL",
        "FINANCIAL_AUTHORIZATION",
    )

    with patch(
        "backend.app.services.approval_service.get_connection",
        return_value=connection,
    ), patch(
        "backend.app.security.rbac.has_permission",
        return_value=True,
    ), patch(
        "backend.app.services.approval_workflow.validate_approval_decision",
    ):
        with pytest.raises(
            PermissionError,
            match="Financial authorization is not enabled",
        ):
            decide_approval_request(
                approval_id=999,
                decided_by="finance.approver1",
                actor_role="finance_approver",
                decision_status="APPROVED",
                reason="Testing financial authorization guard",
            )

    executed_queries = [
        call.args[0].strip().upper()
        for call in cursor.execute.call_args_list
    ]

    assert not any(
        query.startswith("UPDATE")
        for query in executed_queries
    )
    assert not any(
        query.startswith("INSERT")
        for query in executed_queries
    )
