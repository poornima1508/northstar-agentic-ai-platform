"""Tests for the Northstar financial authorization policy."""

from decimal import Decimal
from unittest.mock import patch

import pytest

from backend.app.security.financial_authorization import (
    validate_financial_authorization,
)


def test_unauthorized_role_is_denied():
    with pytest.raises(PermissionError, match="lacks financial authorization"):
        validate_financial_authorization(
            "finance_approver", Decimal("100.00"), "USD"
        )


@pytest.mark.parametrize(
    "amount",
    [Decimal("0.01"), Decimal("9999.99"), Decimal("10000.00")],
)
def test_valid_amounts_with_mocked_permission(amount):
    with patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        validate_financial_authorization("finance_approver", amount, "USD")


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("10000.01"),
        Decimal("54500.00"),
    ],
)
def test_amounts_above_limit_are_denied(amount):
    with patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        with pytest.raises(PermissionError, match="exceeds"):
            validate_financial_authorization("finance_approver", amount, "USD")


@pytest.mark.parametrize("currency", ["EUR", "INR", "", None, "usd"])
def test_unsupported_currency_is_denied(currency):
    with patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        with pytest.raises(PermissionError, match="USD currency"):
            validate_financial_authorization(
                "finance_approver", Decimal("100.00"), currency
            )


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("0"),
        Decimal("-1"),
        Decimal("NaN"),
        Decimal("Infinity"),
        "not-a-number",
        None,
        True,
        100.50,
    ],
)
def test_invalid_amounts_are_denied(amount):
    with patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        with pytest.raises(PermissionError):
            validate_financial_authorization("finance_approver", amount, "USD")


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("9999.999"),
        Decimal("10000.001"),
        Decimal("100.001"),
        Decimal("0.001"),
    ],
)
def test_fractional_cent_amounts_are_denied(amount):
    with patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        with pytest.raises(PermissionError, match="cent-level precision"):
            validate_financial_authorization(
                "finance_approver", amount, "USD"
            )


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("100.00"),
        Decimal("100.000"),
        Decimal("9999.99"),
        Decimal("10000.00"),
    ],
)
def test_exact_cent_amounts_are_allowed(amount):
    with patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        validate_financial_authorization(
            "finance_approver", amount, "USD"
        )


def test_extremely_large_amount_is_denied_safely():
    from decimal import Decimal
    from unittest.mock import patch
    import pytest

    from backend.app.security.financial_authorization import (
        validate_financial_authorization,
    )

    with patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        with pytest.raises(PermissionError, match="exceeds"):
            validate_financial_authorization(
                "finance_approver",
                Decimal("999999999999999999999999999999999.99"),
                "USD",
            )
