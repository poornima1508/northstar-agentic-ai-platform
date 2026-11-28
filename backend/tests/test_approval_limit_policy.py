"""Regression tests for the AP Manager approval limit."""

from decimal import Decimal

import pytest

from backend.app.services.approval_limit_policy import (
    validate_ap_manager_approval,
)


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("0.01"),
        Decimal("9999.99"),
        Decimal("10000.00"),
    ],
)
def test_valid_approval_amounts(amount):
    validate_ap_manager_approval(amount, "APPROVED")


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("10000.01"),
        Decimal("25000.00"),
    ],
)
def test_amounts_above_limit_are_rejected(amount):
    with pytest.raises(PermissionError, match="exceeds"):
        validate_ap_manager_approval(amount, "APPROVED")


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("0"),
        Decimal("-1"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("100.001"),
        Decimal("9999.999"),
        "not-a-number",
        None,
    ],
)
def test_invalid_approval_amounts_are_rejected(amount):
    with pytest.raises((ValueError, PermissionError)):
        validate_ap_manager_approval(amount, "APPROVED")


def test_rejection_is_allowed_above_approval_limit():
    validate_ap_manager_approval(Decimal("25000.00"), "REJECTED")


def test_invalid_decision_status_is_rejected():
    with pytest.raises(ValueError, match="Invalid approval decision"):
        validate_ap_manager_approval(Decimal("100.00"), "PENDING_APPROVAL")
