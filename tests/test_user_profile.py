import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas.user_profile import UserProfile


class UserProfileTests(unittest.TestCase):
    def test_missing_profile_uses_safe_defaults(self):
        profile = UserProfile.load(Path("/path/that/does/not/exist"))
        self.assertEqual(profile.response_style, "balanced")
        self.assertEqual(profile.programming_level, "intermediate")

    def test_valid_profile_is_loaded(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            path.write_text(
                json.dumps(
                    {
                        "preferred_language": "fr",
                        "response_style": "concise",
                        "math_level": "advanced",
                        "programming_languages": ["Python"],
                    }
                ),
                encoding="utf-8",
            )
            profile = UserProfile.load(path)
        self.assertEqual(profile.preferred_language, "fr")
        self.assertEqual(profile.math_level, "advanced")
        self.assertEqual(profile.programming_languages, ("Python",))

    def test_unknown_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            UserProfile.from_mapping({"can_delete_data": True})

    def test_unbounded_custom_instructions_are_rejected(self):
        with self.assertRaises(ValueError):
            UserProfile.from_mapping({"custom_instructions": "x" * 501})


if __name__ == "__main__":
    unittest.main()
