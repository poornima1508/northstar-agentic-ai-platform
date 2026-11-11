import json
import logging
import unittest

from backend.app.logging_config import JSONFormatter


class TestStructuredLogging(unittest.TestCase):

    def test_request_fields_are_separate_json_fields(self):
        formatter = JSONFormatter()

        record = logging.LogRecord(
            name="northstar.finance.api",
            level=logging.INFO,
            pathname=__file__,
            lineno=10,
            msg="Request completed",
            args=(),
            exc_info=None,
        )

        record.request_id = "test-request-123"
        record.method = "GET"
        record.path = "/health"
        record.status = 200

        log_data = json.loads(formatter.format(record))

        self.assertEqual(
            log_data["request_id"],
            "test-request-123",
        )
        self.assertEqual(log_data["method"], "GET")
        self.assertEqual(log_data["path"], "/health")
        self.assertEqual(log_data["status"], 200)
        self.assertEqual(
            log_data["message"],
            "Request completed",
        )


if __name__ == "__main__":
    unittest.main()
