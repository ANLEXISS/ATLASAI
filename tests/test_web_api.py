import os
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from atlas.chat import ChatEngine
from atlas.config import Settings
from atlas.llm import ModelDecision
from atlas.tooling import ToolRegistry
from atlas.web_api import create_app


class FakeModel:
    def decide(self, text, _catalog, **_kwargs):
        return ModelDecision("answer", f"Echo: {text}")

    def adapt_response(self, answer, _profile, _model):
        return answer


class WebApiTests(unittest.TestCase):
    def test_chat_session_and_clear(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            root = Path(directory)
            (root / "atlas" / "prompts").mkdir(parents=True)
            (root / "atlas" / "prompts" / "system.md").write_text("prompt", encoding="utf-8")
            settings = Settings.from_env(root)
            engine = ChatEngine(settings, model=FakeModel(), tools=ToolRegistry())
            client = TestClient(create_app(settings, engine))

            response = client.post("/api/chat", json={"message": "Bonjour", "domain": "general"})
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["answer"], "Echo: Bonjour")
            self.assertEqual(payload["domain"], "general")
            self.assertTrue(payload["session_id"])
            self.assertTrue(payload["assistant_message_id"])

            history = client.get(f"/api/conversations/{payload['session_id']}")
            self.assertEqual(history.status_code, 200)
            self.assertEqual(len(history.json()["messages"]), 2)

            listed = client.get("/api/conversations").json()["conversations"]
            self.assertEqual(listed[0]["id"], payload["session_id"])

            cleared = client.delete(f"/api/sessions/{payload['session_id']}")
            self.assertEqual(cleared.status_code, 200)
            self.assertTrue(cleared.json()["cleared"])
            self.assertEqual(client.get(f"/api/conversations/{payload['session_id']}").status_code, 404)

    def test_feedback_and_dataset_preparation(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            root = Path(directory)
            (root / "atlas" / "prompts").mkdir(parents=True)
            (root / "atlas" / "prompts" / "system.md").write_text("prompt", encoding="utf-8")
            settings = Settings.from_env(root)
            client = TestClient(
                create_app(settings, ChatEngine(settings, model=FakeModel(), tools=ToolRegistry()))
            )
            chat = client.post("/api/chat", json={"message": "Bonjour", "domain": "general"}).json()
            feedback = client.post(
                f"/api/conversations/{chat['session_id']}/feedback",
                json={"message_id": chat["assistant_message_id"], "rating": "positive"},
            )
            self.assertEqual(feedback.status_code, 200)
            prepared = client.post("/api/fine-tuning/prepare", json={})
            self.assertEqual(prepared.status_code, 200)
            self.assertEqual(prepared.json()["examples"], 1)

    def test_rejects_unknown_fields(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            root = Path(directory)
            (root / "atlas" / "prompts").mkdir(parents=True)
            (root / "atlas" / "prompts" / "system.md").write_text("prompt", encoding="utf-8")
            settings = Settings.from_env(root)
            engine = ChatEngine(settings, model=FakeModel(), tools=ToolRegistry())
            client = TestClient(create_app(settings, engine))
            response = client.post("/api/chat", json={"message": "Bonjour", "unexpected": True})
            self.assertEqual(response.status_code, 422)

    def test_confirmed_shutdown_calls_runtime_callback(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            root = Path(directory)
            (root / "atlas" / "prompts").mkdir(parents=True)
            (root / "atlas" / "prompts" / "system.md").write_text("prompt", encoding="utf-8")
            settings = Settings.from_env(root)
            stopped = threading.Event()
            client = TestClient(
                create_app(
                    settings,
                    ChatEngine(settings, model=FakeModel(), tools=ToolRegistry()),
                    shutdown_callback=stopped.set,
                )
            )
            denied = client.post("/api/shutdown", json={"confirm": False})
            self.assertEqual(denied.status_code, 422)
            accepted = client.post("/api/shutdown", json={"confirm": True})
            self.assertEqual(accepted.status_code, 200)
            self.assertTrue(stopped.wait(1))


if __name__ == "__main__":
    unittest.main()
