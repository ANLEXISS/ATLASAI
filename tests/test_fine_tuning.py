import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from atlas.conversation_store import ConversationStore
from atlas.fine_tuning import FineTuningDataset


class FineTuningDatasetTests(unittest.TestCase):
    def test_exports_only_approved_or_corrected_answers(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            store = ConversationStore(root / "conversations")
            conversation = store.create()
            _, ignored = store.append_exchange(conversation["id"], "Ignorée", "Sans avis", "general")
            _, approved = store.append_exchange(conversation["id"], "Bonne ?", "Oui", "general")
            _, corrected = store.append_exchange(conversation["id"], "Mauvaise ?", "Non", "general")
            store.feedback(conversation["id"], approved["id"], "positive")
            store.feedback(conversation["id"], corrected["id"], "negative", "Réponse corrigée")

            manifest = FineTuningDataset(store, root / "training").prepare()
            lines = [
                json.loads(line)
                for line in Path(manifest["dataset"]).read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual(manifest["examples"], 2)
            self.assertEqual(lines[0]["messages"][1]["content"], "Oui")
            self.assertEqual(lines[1]["messages"][1]["content"], "Réponse corrigée")
            self.assertNotIn(ignored["id"], str(lines))


if __name__ == "__main__":
    unittest.main()
