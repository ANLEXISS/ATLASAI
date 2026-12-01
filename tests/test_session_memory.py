import unittest

from atlas.session_memory import SessionMemory


class SessionMemoryTests(unittest.TestCase):
    def test_memory_expires(self):
        now = [0.0]
        memory = SessionMemory(ttl_seconds=10, clock=lambda: now[0])
        memory.add("user", "hello")
        now[0] = 11
        self.assertEqual(memory.messages(), [])

    def test_old_messages_are_compacted(self):
        memory = SessionMemory(max_turns=1, max_characters=500)
        memory.add("user", "first")
        memory.add("assistant", "second")
        memory.add("user", "third")
        messages = memory.messages()
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("first", messages[0]["content"])
        self.assertLessEqual(len(memory), 2)

    def test_clear_removes_messages_and_summary(self):
        memory = SessionMemory(max_turns=1)
        memory.add("user", "one")
        memory.add("assistant", "two")
        memory.add("user", "three")
        memory.clear()
        self.assertEqual(memory.messages(), [])


if __name__ == "__main__":
    unittest.main()
