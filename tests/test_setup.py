import unittest

from atlas.setup import render_environment


class SetupTests(unittest.TestCase):
    def test_selected_modes_replace_only_matching_settings(self):
        template = "ATLAS_INFERENCE_PROFILE=auto\nATLAS_INPUT_MODE=auto\nOTHER=value\n"
        rendered = render_environment(template, "nvidia", "text")
        self.assertIn("ATLAS_INFERENCE_PROFILE=nvidia", rendered)
        self.assertIn("ATLAS_INPUT_MODE=text", rendered)
        self.assertIn("OTHER=value", rendered)


if __name__ == "__main__":
    unittest.main()
