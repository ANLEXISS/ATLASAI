import unittest

from atlas.tooling import ToolRegistry


class FakeGoogle:
    def drive_search(self, query, limit=10):
        return {"query": query, "limit": limit}

    def sheets_read(self, spreadsheet_id, cell_range):
        return []

    def sheets_update(self, spreadsheet_id, cell_range, values):
        return {"updated": len(values)}

    def calendar_list(self, time_min, time_max, limit=10):
        return []

    def calendar_create(self, summary, start, end, time_zone, description=""):
        return {"summary": summary}

    def contacts_search(self, query, limit=10):
        return []


class ToolRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry(FakeGoogle())

    def test_catalog_marks_writes(self):
        entries = {item["name"]: item for item in self.registry.catalog()}
        self.assertFalse(entries["wikipedia_lookup"]["mutating"])
        self.assertFalse(entries["google_drive_search"]["mutating"])
        self.assertTrue(entries["google_sheets_update"]["mutating"])

    def test_validated_read_executes(self):
        result = self.registry.execute("google_drive_search", {"query": "budget", "limit": 3})
        self.assertEqual(result, {"query": "budget", "limit": 3})

    def test_unknown_argument_is_rejected(self):
        with self.assertRaises(ValueError):
            self.registry.execute("google_drive_search", {"query": "x", "delete": True})

    def test_missing_argument_is_rejected(self):
        with self.assertRaises(ValueError):
            self.registry.execute("google_sheets_read", {"spreadsheet_id": "id"})


if __name__ == "__main__":
    unittest.main()
