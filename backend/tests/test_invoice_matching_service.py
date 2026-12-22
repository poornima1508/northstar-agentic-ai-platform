import unittest
from unittest.mock import patch

from backend.app import database
from backend.app.services.invoice_matching_service import evaluate_invoice


class TestInvoiceMatchingService(unittest.TestCase):

    def setUp(self):
        self.connection_patch = patch(
            "backend.app.services.invoice_matching_service.get_finance_reader_connection",
            side_effect=self.get_test_connection,
        )
        self.connection_patch.start()
        self.addCleanup(self.connection_patch.stop)

    def get_test_connection(self):
        config = database.load_db_config()
        config["DB_NAME"] = "northstar_finance_test"

        import psycopg

        return psycopg.connect(
            host=config["DB_HOST"],
            port=config["DB_PORT"],
            dbname=config["DB_NAME"],
            user=config["DB_USER"],
            password=config["DB_PASSWORD"],
            connect_timeout=5,
        )

    def test_invoice_10482(self):
        result = evaluate_invoice("INV-10482")

        self.assertEqual(result["invoice_id"], "INV-10482")
        self.assertEqual(result["evaluation_status"], "BLOCKED")
        self.assertEqual(result["line_count"], 2)

        exceptions_by_line = {
            line["invoice_line_id"]: line["exceptions"]
            for line in result["lines"]
        }

        self.assertEqual(
            exceptions_by_line["INVL-10482-01"],
            ["PRICE_EXCEPTION"],
        )

        self.assertEqual(
            exceptions_by_line["INVL-10482-02"],
            ["RECEIPT_SHORTAGE"],
        )

    def evaluate_with_second_invoice(self, invoice_id, quantity, status="DRAFT"):
        """Bill INV-10483's order line again. The extra invoice is never saved."""
        def connection_with_second_invoice():
            connection = self.get_test_connection()
            connection.execute(
                "INSERT INTO supplier_invoices (invoice_id, supplier_id, po_id, "
                "supplier_invoice_number, invoice_date, due_date, currency_code, "
                "total_amount, status) VALUES ('INV-SECOND', 'SUP-0002', "
                "'PO-20842', 'SECOND-1', '2026-11-12', '2026-12-27', 'USD', "
                "1.00, %s)", (status,),
            )
            connection.execute(
                "INSERT INTO supplier_invoice_lines (invoice_line_id, invoice_id, "
                "po_id, po_line_id, line_number, quantity_invoiced, unit_price) "
                "VALUES ('INVL-SECOND', 'INV-SECOND', 'PO-20842', "
                "'POL-20842-01', 1, %s, 25.00)", (quantity,),
            )
            return connection  # closed without a commit, so it is rolled back

        with patch(
            "backend.app.services.invoice_matching_service"
            ".get_finance_reader_connection", connection_with_second_invoice,
        ):
            return evaluate_invoice(invoice_id)

    def test_same_goods_on_two_invoices_blocks_both(self):
        # 100 were delivered, and INV-10483 already bills for all of them.
        for invoice_id in ("INV-SECOND", "INV-10483"):
            result = self.evaluate_with_second_invoice(invoice_id, 100)
            self.assertEqual(result["evaluation_status"], "BLOCKED", invoice_id)
            self.assertEqual(result["lines"][0]["exceptions"], ["TOTAL_OVERBILLED"])

        self.assertEqual(
            evaluate_invoice("INV-10483")["evaluation_status"], "MATCHED"
        )

    def test_cancelled_invoice_is_not_counted(self):
        result = self.evaluate_with_second_invoice("INV-10483", 100, "CANCELLED")
        self.assertEqual(result["evaluation_status"], "MATCHED")

    def test_unknown_invoice(self):
        with self.assertRaises(ValueError):
            evaluate_invoice("INV-DOES-NOT-EXIST")


if __name__ == "__main__":
    unittest.main()
