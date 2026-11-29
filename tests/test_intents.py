import unittest

from atlas.intents import Intent, is_explicit_confirmation, normalize, parse_command


class IntentTests(unittest.TestCase):
    def test_normalization_is_case_and_whitespace_insensitive(self):
        self.assertEqual(normalize("  Hello   ATLAS! "), "hello atlas")

    def test_explicit_web_search(self):
        command = parse_command("Search the web for local weather")
        self.assertEqual(command.intent, Intent.WEB_SEARCH)
        self.assertEqual(command.query, "local weather")

    def test_wikipedia_search(self):
        command = parse_command("Search Wikipedia Ada Lovelace")
        self.assertEqual(command.intent, Intent.WIKIPEDIA_SEARCH)
        self.assertEqual(command.query, "ada lovelace")

    def test_generic_search_defaults_to_wikipedia(self):
        command = parse_command("search for Alan Turing")
        self.assertEqual(command.intent, Intent.WIKIPEDIA_SEARCH)
        self.assertEqual(command.query, "alan turing")

    def test_email_is_reachable(self):
        self.assertEqual(parse_command("send an email").intent, Intent.EMAIL)

    def test_shutdown_precedes_other_words(self):
        self.assertEqual(parse_command("shut down and show the time").intent, Intent.SHUTDOWN)

    def test_confirmation_is_explicit(self):
        self.assertTrue(is_explicit_confirmation("Yes, please."))
        self.assertTrue(is_explicit_confirmation("oui"))
        self.assertFalse(is_explicit_confirmation("yesterday"))
        self.assertFalse(is_explicit_confirmation("I guess so"))


if __name__ == "__main__":
    unittest.main()
