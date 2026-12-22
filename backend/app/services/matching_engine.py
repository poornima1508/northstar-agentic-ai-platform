from decimal import Decimal


def check_price_variance(
    po_unit_price: Decimal,
    invoice_unit_price: Decimal,
    tolerance_percent: Decimal = Decimal("5.00"),
) -> dict:
    """
    Compare an invoice unit price against its purchase order price.

    Returns the variance amount, percentage, and validation result.
    """

    if po_unit_price < 0:
        raise ValueError("PO unit price cannot be negative")

    if invoice_unit_price < 0:
        raise ValueError("Invoice unit price cannot be negative")

    if tolerance_percent < 0:
        raise ValueError("Tolerance cannot be negative")

    price_difference = invoice_unit_price - po_unit_price

    if po_unit_price == 0:
        # A free item has no meaningful percentage: any charge is an exception.
        variance_percent = Decimal("0") if price_difference == 0 else None
        exceeds_tolerance = price_difference != 0
    else:
        variance_percent = (
            price_difference / po_unit_price
        ) * Decimal("100")
        exceeds_tolerance = abs(variance_percent) > tolerance_percent

    return {
        "po_unit_price": po_unit_price,
        "invoice_unit_price": invoice_unit_price,
        "price_difference": price_difference,
        "variance_percent": variance_percent,
        "tolerance_percent": tolerance_percent,
        "exceeds_tolerance": exceeds_tolerance,
        "status": "PRICE_EXCEPTION" if exceeds_tolerance else "PASS",
    }


def check_quantity_match(
    po_quantity: Decimal,
    received_quantity: Decimal,
    invoiced_quantity: Decimal,
    other_invoiced_quantity: Decimal = Decimal("0"),
) -> dict:
    """
    Compare invoiced quantity against ordered and received quantities.

    Received quantity must represent accepted goods from POSTED receipts.
    Other invoiced quantity is what other invoices bill for the same order line.
    """

    if po_quantity <= 0:
        raise ValueError("PO quantity must be greater than zero")

    if received_quantity < 0:
        raise ValueError("Received quantity cannot be negative")

    if invoiced_quantity <= 0:
        raise ValueError("Invoiced quantity must be greater than zero")

    if other_invoiced_quantity < 0:
        raise ValueError("Other invoiced quantity cannot be negative")

    if received_quantity > po_quantity:
        raise ValueError("Received quantity cannot exceed PO quantity")

    exceeds_ordered = invoiced_quantity > po_quantity
    exceeds_received = invoiced_quantity > received_quantity

    # Each invoice can look fine alone while together they bill the goods twice.
    total_exceeds_received = (
        other_invoiced_quantity > 0
        and invoiced_quantity + other_invoiced_quantity > received_quantity
    )

    missing_receipt_quantity = max(
        invoiced_quantity - received_quantity,
        Decimal("0"),
    )

    if exceeds_ordered:
        status = "OVER_INVOICED"
    elif exceeds_received:
        status = "RECEIPT_SHORTAGE"
    elif total_exceeds_received:
        status = "TOTAL_OVERBILLED"
    else:
        status = "PASS"

    return {
        "po_quantity": po_quantity,
        "received_quantity": received_quantity,
        "invoiced_quantity": invoiced_quantity,
        "other_invoiced_quantity": other_invoiced_quantity,
        "missing_receipt_quantity": missing_receipt_quantity,
        "exceeds_ordered": exceeds_ordered,
        "exceeds_received": exceeds_received,
        "total_exceeds_received": total_exceeds_received,
        "status": status,
    }


def evaluate_invoice_line(
    po_quantity: Decimal,
    received_quantity: Decimal,
    invoiced_quantity: Decimal,
    po_unit_price: Decimal,
    invoice_unit_price: Decimal,
    tolerance_percent: Decimal = Decimal("5.00"),
    other_invoiced_quantity: Decimal = Decimal("0"),
) -> dict:
    """
    Evaluate price and quantity controls for one invoice line.
    """

    price_result = check_price_variance(
        po_unit_price=po_unit_price,
        invoice_unit_price=invoice_unit_price,
        tolerance_percent=tolerance_percent,
    )

    quantity_result = check_quantity_match(
        po_quantity=po_quantity,
        received_quantity=received_quantity,
        invoiced_quantity=invoiced_quantity,
        other_invoiced_quantity=other_invoiced_quantity,
    )

    exceptions = []

    if price_result["status"] != "PASS":
        exceptions.append(price_result["status"])

    if quantity_result["status"] != "PASS":
        exceptions.append(quantity_result["status"])

    if (quantity_result["total_exceeds_received"]
            and "TOTAL_OVERBILLED" not in exceptions):
        exceptions.append("TOTAL_OVERBILLED")

    return {
        "status": "BLOCKED" if exceptions else "MATCHED",
        "exceptions": exceptions,
        "price_check": price_result,
        "quantity_check": quantity_result,
    }
