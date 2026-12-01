import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from atlas.app import AtlasApp
from atlas.config import Settings
from atlas.llm import ModelDecision


class FakeModel:
    def __init__(self):
        self.calls = []

    def decide(self, text, catalog, **kwargs):
        self.calls.append((text, catalog, kwargs))
        return ModelDecision("answer", "réponse")

    def adapt_response(self, answer, _profile, _model):
        return answer


class AtlasAppIntegrationTests(unittest.TestCase):
    def test_specialist_route_and_session_history(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            root = Path(directory)
            (root / "atlas" / "prompts").mkdir(parents=True)
            (root / "atlas" / "prompts" / "system.md").write_text(
                "{{USER_PROFILE}} {{TOOL_CATALOG}}", encoding="utf-8"
            )
            fake = FakeModel()
            with patch("atlas.app.LocalModelClient", return_value=fake):
                app = AtlasApp(Settings.from_env(root), text_mode=True)
            self.assertTrue(app.handle("/math Résous 2 + 2"))
            self.assertEqual(fake.calls[0][2]["model"], "atlas-general")
            self.assertEqual(fake.calls[0][0], "Résous 2 + 2")
            self.assertTrue(app.handle("Explique davantage"))
            self.assertTrue(fake.calls[1][2]["history"])

    def test_clear_memory_command(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            root = Path(directory)
            (root / "atlas" / "prompts").mkdir(parents=True)
            (root / "atlas" / "prompts" / "system.md").write_text("prompt", encoding="utf-8")
            with patch("atlas.app.LocalModelClient", return_value=FakeModel()):
                app = AtlasApp(Settings.from_env(root), text_mode=True)
            app.memory.add("user", "private")
            app.handle("oublie cette conversation")
            self.assertEqual(len(app.memory), 0)


if __name__ == "__main__":
    unittest.main()
