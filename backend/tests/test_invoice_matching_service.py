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

    def test_unknown_invoice(self):
        with self.assertRaises(ValueError):
            evaluate_invoice("INV-DOES-NOT-EXIST")


if __name__ == "__main__":
    unittest.main()
