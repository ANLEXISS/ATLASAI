import unittest
from pathlib import Path

from atlas.llm import LocalModelClient, ModelProtocolError, parse_decision


class ModelDecisionTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
