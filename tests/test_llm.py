import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from atlas.llm import LocalModelClient, ModelProtocolError, answer_needs_repair, parse_decision


class ModelDecisionTests(unittest.TestCase):
    def test_obvious_placeholder_and_missing_code_are_repaired(self):
        self.assertTrue(answer_needs_repair("Quel est ton but ?", "short answer"))
        self.assertTrue(
            answer_needs_repair(
                "Écris une méthode récursive",
                "Voici un exemple de méthode récursive en Python:",
                "code",
            )
        )
        self.assertFalse(answer_needs_repair("Réponds seulement oui", "Oui"))
        self.assertTrue(answer_needs_repair("Quel est ton but ?", "Je suis là pour aider.", "general"))
        self.assertTrue(
            answer_needs_repair(
                "Cite ses œuvres principales",
                "Ses œuvres sont Crime et Châtiment (ou",
                "general",
            )
        )

    def test_answer_json(self):
        decision = parse_decision('{"kind":"answer","message":"Bonjour"}', set())
        self.assertEqual(decision.kind, "answer")
        self.assertEqual(decision.message, "Bonjour")

    def test_thinking_block_is_removed(self):
        raw = '<think>private reasoning</think>\n{"kind":"answer","message":"Done"}'
        self.assertEqual(parse_decision(raw, set()).message, "Done")

    def test_allowed_tool(self):
        raw = (
            '{"kind":"tool","tool":"google_drive_search",'
            '"arguments":{"query":"budget"},"message":"Searching"}'
        )
        decision = parse_decision(raw, {"google_drive_search"})
        self.assertEqual(decision.tool, "google_drive_search")

    def test_unknown_tool_is_rejected(self):
        raw = '{"kind":"tool","tool":"shell","arguments":{},"message":"Run it"}'
        with self.assertRaises(ModelProtocolError):
            parse_decision(raw, {"google_drive_search"})

    def test_extra_fields_are_rejected(self):
        raw = '{"kind":"answer","message":"Hi","secret":"ignored"}'
        with self.assertRaises(ModelProtocolError):
            parse_decision(raw, set())

    def test_remote_endpoint_requires_explicit_opt_in(self):
        with self.assertRaises(ValueError):
            LocalModelClient("https://example.com/v1", "qwen", Path("prompt.md"))

    def test_loopback_endpoint_is_allowed(self):
        client = LocalModelClient("http://127.0.0.1:8080/v1", "qwen", Path("prompt.md"))
        self.assertEqual(client.base_url, "http://127.0.0.1:8080/v1")

    def test_request_can_select_a_specialist_model(self):
        with TemporaryDirectory() as directory:
            prompt = Path(directory) / "prompt.md"
            prompt.write_text("{{USER_PROFILE}} {{TOOL_CATALOG}}", encoding="utf-8")
            client = LocalModelClient("http://127.0.0.1:8080/v1", "atlas-general", prompt)
            response = Mock()
            response.raise_for_status.return_value = None
            response.json.return_value = {
                "choices": [{"message": {"content": '{"kind":"answer","message":"ok"}'}}]
            }
            with patch("requests.post", return_value=response) as post:
                decision = client.decide("Écris du Python", [], model="atlas-code")
        self.assertEqual(decision.message, "ok")
        self.assertEqual(post.call_args.kwargs["json"]["model"], "atlas-code")


if __name__ == "__main__":
    unittest.main()
