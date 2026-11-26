"""Unit tests for the completed investigation dashboard metric."""

from unittest.mock import MagicMock, patch

import pytest

from backend.app.services.dashboard_metrics_service import (
    count_completed_investigations,
)


@pytest.mark.parametrize("count", [0, 1, 5, 100])
def test_counts_completed_investigations(count):
    connection = MagicMock()
    cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (count,)

    with patch(
        "backend.app.services.dashboard_metrics_service.get_connection",
        return_value=connection,
    ):
        result = count_completed_investigations()

    assert result == count

    cursor.execute.assert_called_once()
    sql, parameters = cursor.execute.call_args.args

    assert "COUNT(*)" in sql
    assert "public.invoice_audit_events" in sql
    assert "event_type = %s" in sql
    assert parameters == ("INVESTIGATION_COMPLETED",)


def test_missing_database_result_raises_error():
    connection = MagicMock()
    cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    with patch(
        "backend.app.services.dashboard_metrics_service.get_connection",
        return_value=connection,
    ):
        with pytest.raises(RuntimeError, match="returned no result"):
            count_completed_investigations()


def test_database_failure_propagates():
    with patch(
        "backend.app.services.dashboard_metrics_service.get_connection",
        side_effect=RuntimeError("Database unavailable"),
    ):
        with pytest.raises(RuntimeError, match="Database unavailable"):
            count_completed_investigations()
