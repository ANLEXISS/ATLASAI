import logging
import unittest

from atlas.app import RedactionFilter


class LoggingTests(unittest.TestCase):
    def test_filter_redacts_email_and_token(self):
        record = logging.LogRecord(
            "test",
            logging.INFO,
            __file__,
            1,
            "Contact me@example.com token=secret-value",
            (),
            None,
        )
        RedactionFilter().filter(record)
        self.assertNotIn("me@example.com", record.getMessage())
        self.assertNotIn("secret-value", record.getMessage())


if __name__ == "__main__":
    unittest.main()
