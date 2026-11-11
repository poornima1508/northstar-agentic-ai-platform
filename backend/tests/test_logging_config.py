import json
import logging
import unittest

from backend.app.logging_config import JSONFormatter


class TestJSONLogging(unittest.TestCase):

    def test_json_log_format(self):
        formatter = JSONFormatter()

        record = logging.LogRecord(
            name="northstar.finance.api",
            level=logging.INFO,
            pathname=__file__,
            lineno=10,
            msg="Test log message",
            args=(),
            exc_info=None,
        )

        formatted_log = formatter.format(record)
        log_data = json.loads(formatted_log)

        self.assertEqual(log_data["level"], "INFO")
        self.assertEqual(
            log_data["logger"],
            "northstar.finance.api",
        )
        self.assertEqual(
            log_data["message"],
            "Test log message",
        )
        self.assertIn("timestamp", log_data)


if __name__ == "__main__":
    unittest.main()
