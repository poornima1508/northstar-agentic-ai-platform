"""Tests for read-only financial authorization preflight."""

from decimal import Decimal
from unittest.mock import patch

import pytest

from backend.app.services.financial_authorization_service import (
    check_invoice_financial_authorization,
)


def invoice_details(amount, currency="USD"):
    return {
        "invoice_id": "INV-TEST",
        "total_amount": Decimal(amount),
        "currency_code": currency,
    }


def test_authorization_permission_denied():
    with patch(
        "backend.app.services.financial_authorization_service."
        "get_invoice_financial_details",
        return_value=invoice_details("2500.00"),
    ), patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=False,
    ):
        with pytest.raises(
            PermissionError,
            match="Actor lacks financial authorization permission",
        ):
            check_invoice_financial_authorization(
                "INV-TEST", "finance_approver"
            )


def test_invoice_above_limit_denied():
    with patch(
        "backend.app.services.financial_authorization_service."
        "get_invoice_financial_details",
        return_value=invoice_details("54500.00"),
    ), patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        with pytest.raises(PermissionError, match="exceeds"):
            check_invoice_financial_authorization(
                "INV-TEST", "finance_approver"
            )


def test_invoice_within_limit_passes_preflight():
    with patch(
        "backend.app.services.financial_authorization_service."
        "get_invoice_financial_details",
        return_value=invoice_details("2500.00"),
    ), patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        result = check_invoice_financial_authorization(
            "INV-TEST", "finance_approver"
        )

    assert result["authorized_amount"] == Decimal("2500.00")
    assert result["currency_code"] == "USD"
    assert result["policy_check_passed"] is True


def test_non_usd_invoice_denied():
    with patch(
        "backend.app.services.financial_authorization_service."
        "get_invoice_financial_details",
        return_value=invoice_details("2500.00", "EUR"),
    ), patch(
        "backend.app.security.financial_authorization.has_permission",
        return_value=True,
    ):
        with pytest.raises(PermissionError, match="USD"):
            check_invoice_financial_authorization(
                "INV-TEST", "finance_approver"
            )


def test_missing_invoice_fails_closed():
    with patch(
        "backend.app.services.financial_authorization_service."
        "get_invoice_financial_details",
        side_effect=ValueError("Invoice not found."),
    ):
        with pytest.raises(ValueError, match="Invoice not found"):
            check_invoice_financial_authorization(
                "INV-MISSING", "finance_approver"
            )
