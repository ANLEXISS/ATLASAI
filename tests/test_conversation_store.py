import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from atlas.conversation_store import ConversationStore


class ConversationStoreTests(unittest.TestCase):
    def test_conversation_survives_new_store_instance(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            store = ConversationStore(path)
            conversation = store.create()
            user, assistant = store.append_exchange(
                conversation["id"], "Parle-moi de Dostoïevski", "Écrivain russe.", "general"
            )

            restored = ConversationStore(path).get(conversation["id"])
            self.assertEqual([user["id"], assistant["id"]], [item["id"] for item in restored["messages"]])
            self.assertIn("Dostoïevski", restored["title"])
            self.assertEqual(store.list()[0]["message_count"], 2)
            self.assertEqual(path.joinpath(f"{conversation['id']}.json").stat().st_mode & 0o777, 0o600)

    def test_feedback_is_explicit_and_persisted(self):
        with TemporaryDirectory() as directory:
            store = ConversationStore(Path(directory))
            conversation = store.create()
            _, assistant = store.append_exchange(conversation["id"], "Question", "Réponse", "general")
            saved = store.feedback(conversation["id"], assistant["id"], "negative", "Réponse corrigée")
            self.assertEqual(saved["feedback"]["preferred_response"], "Réponse corrigée")
            raw = json.loads(Path(directory, f"{conversation['id']}.json").read_text(encoding="utf-8"))
            self.assertEqual(raw["messages"][1]["feedback"]["rating"], "negative")


if __name__ == "__main__":
    unittest.main()
