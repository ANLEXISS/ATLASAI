import sys
import unittest

from atlas.service import process_commands


class ServiceTests(unittest.TestCase):
    def test_process_commands_use_current_python_and_requested_profile(self):
        model, web = process_commands("cpu")
        self.assertEqual(model, [sys.executable, "-m", "atlas.model_server", "--profile", "cpu"])
        self.assertEqual(web, [sys.executable, "-m", "atlas.web_api"])


if __name__ == "__main__":
    unittest.main()
