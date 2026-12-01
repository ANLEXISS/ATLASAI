import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from atlas.chat import ChatEngine, needs_conversation_history
from atlas.config import Settings
from atlas.llm import ModelDecision


class FakeModel:
    def __init__(self, decision=None):
        self.decision = decision or ModelDecision("answer", "Réponse locale")
        self.calls = []

    def decide(self, text, catalog, **kwargs):
        self.calls.append((text, catalog, kwargs))
        return self.decision

    def adapt_response(self, answer, _profile, _model):
        return answer


class FakeTool:
    name = "write_data"
    mutating = True

    def validate(self, arguments):
        return arguments


class FakeTools:
    def __init__(self):
        self.executions = []

    def catalog(self):
        return [{"name": "write_data"}]

    def get(self, _name):
        return FakeTool()

    def execute(self, name, arguments):
        self.executions.append((name, arguments))
        return {"updated": True}


class ChatEngineTests(unittest.TestCase):
    def test_every_non_empty_message_can_use_conversation_history(self):
        self.assertTrue(needs_conversation_history("Explique ça davantage"))
        self.assertTrue(needs_conversation_history("Quelle est son œuvre la plus significative ?"))
        self.assertFalse(needs_conversation_history("  "))

    def settings(self, root):
        (root / "atlas" / "prompts").mkdir(parents=True)
        (root / "atlas" / "prompts" / "system.md").write_text("prompt", encoding="utf-8")
        return Settings.from_env(root)

    def test_forced_specialist_and_memory(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            fake = FakeModel()
            engine = ChatEngine(self.settings(Path(directory)), model=fake, tools=FakeTools())
            memory = engine.new_memory()
            result, pending = engine.chat("Écris du Python", memory, "code")
            self.assertIsNone(pending)
            self.assertEqual(result.domain, "code")
            self.assertEqual(fake.calls[0][2]["model"], "atlas-code")
            self.assertEqual(len(memory), 2)

    def test_followup_receives_previous_exchange(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            fake = FakeModel()
            engine = ChatEngine(self.settings(Path(directory)), model=fake, tools=FakeTools())
            memory = engine.new_memory()
            engine.chat("Parle-moi de Dostoïevski", memory, "general")
            engine.chat("Quelle est son œuvre la plus significative ?", memory, "general")
            history = fake.calls[1][2]["history"]
            self.assertEqual(history[0]["content"], "Parle-moi de Dostoïevski")
            self.assertEqual(history[1]["content"], "Réponse locale")

    def test_mutating_tool_requires_separate_confirmation(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            decision = ModelDecision("tool", "Je vais écrire.", "write_data", {"value": "x"})
            tools = FakeTools()
            engine = ChatEngine(self.settings(Path(directory)), model=FakeModel(decision), tools=tools)
            memory = engine.new_memory()
            result, pending = engine.chat("Modifie mes données", memory, "general")
            self.assertTrue(result.confirmation_required)
            self.assertEqual(tools.executions, [])
            cancelled = engine.confirm(pending, False, memory)
            self.assertIn("annulée", cancelled.answer)
            self.assertEqual(tools.executions, [])


if __name__ == "__main__":
    unittest.main()
