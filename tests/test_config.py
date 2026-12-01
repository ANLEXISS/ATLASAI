import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from atlas.config import Settings


class SettingsTests(unittest.TestCase):
    def test_defaults_and_project_relative_keyword(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            root = Path(directory)
            settings = Settings.from_env(root)
            self.assertEqual(settings.whisper_model, "small")
            self.assertEqual(settings.recording_seconds, 12)
            self.assertEqual(settings.porcupine_keyword_path, root / "bin" / "atlas.ppn")
            self.assertIsNone(settings.email_password)
            self.assertTrue(settings.llm_enabled)
            self.assertFalse(settings.google_enabled)
            self.assertEqual(settings.llm_code_model, "atlas-code")
            self.assertEqual(settings.llm_math_model, "atlas-general")
            self.assertEqual(settings.user_profile_path, root / "config" / "user-profile.json")
            self.assertEqual(settings.system_prompt_path, root / "atlas" / "prompts" / "system.md")
            self.assertEqual(settings.input_mode, "auto")
            self.assertTrue(settings.vad_enabled)
            self.assertTrue(settings.memory_enabled)
            self.assertFalse(settings.conversation_logging)

    def test_invalid_recording_duration_is_rejected(self):
        with (
            patch.dict(os.environ, {"ATLAS_RECORDING_SECONDS": "0"}, clear=True),
            self.assertRaises(ValueError),
        ):
            Settings.from_env()

    def test_explicit_city_avoids_location_requirement(self):
        with patch.dict(os.environ, {"ATLAS_CITY": "Paris"}, clear=True):
            self.assertEqual(Settings.from_env().city, "Paris")

    def test_invalid_input_mode_is_rejected(self):
        with (
            patch.dict(os.environ, {"ATLAS_INPUT_MODE": "telepathy"}, clear=True),
            self.assertRaises(ValueError),
        ):
            Settings.from_env()


if __name__ == "__main__":
    unittest.main()
