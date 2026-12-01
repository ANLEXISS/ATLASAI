import unittest

from atlas.fidelity import verify_rewrite


class FidelityTests(unittest.TestCase):
    def test_preserved_numbers_urls_and_warning_are_accepted(self):
        original = "Warning: use 6 GB. See https://example.com/docs"
        rewritten = "Warning: please use 6 GB. Details: https://example.com/docs"
        self.assertTrue(verify_rewrite(original, rewritten).accepted)

    def test_changed_number_is_rejected(self):
        self.assertFalse(verify_rewrite("Use 6 GB", "Use 8 GB").accepted)

    def test_removed_warning_is_rejected(self):
        self.assertFalse(verify_rewrite("Never delete it", "Delete it if useful").accepted)

    def test_code_blocks_are_rejected(self):
        self.assertFalse(verify_rewrite("```python\nprint(1)\n```", "Same code").accepted)


if __name__ == "__main__":
    unittest.main()
