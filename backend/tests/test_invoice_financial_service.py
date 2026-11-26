"""Tests for the read-only invoice financial lookup."""

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from backend.app.services.invoice_financial_service import (
    get_invoice_financial_details,
)


@pytest.mark.parametrize("invoice_id", ["", "   ", None, 123])
def test_invalid_invoice_id_is_rejected(invoice_id):
    with patch(
        "backend.app.services.invoice_financial_service.get_connection"
    ) as connection:
        with pytest.raises(ValueError, match="Valid invoice ID"):
            get_invoice_financial_details(invoice_id)

        connection.assert_not_called()


def test_missing_invoice_is_rejected():
    connection = MagicMock()
    cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None

    with patch(
        "backend.app.services.invoice_financial_service.get_connection",
        return_value=connection,
    ):
        with pytest.raises(ValueError, match="Invoice not found"):
            get_invoice_financial_details("INV-MISSING")


def test_existing_invoice_returns_authoritative_details():
    connection = MagicMock()
    cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = (
        "INV-10482",
        Decimal("54500.00"),
        "USD",
    )

    with patch(
        "backend.app.services.invoice_financial_service.get_connection",
        return_value=connection,
    ):
        result = get_invoice_financial_details("INV-10482")

    assert result == {
        "invoice_id": "INV-10482",
        "total_amount": Decimal("54500.00"),
        "currency_code": "USD",
    }

    query, parameters = cursor.execute.call_args.args
    assert "FROM public.supplier_invoices" in query
    assert parameters == ("INV-10482",)
