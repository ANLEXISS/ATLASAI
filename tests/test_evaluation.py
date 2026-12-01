import unittest

from atlas.config import PROJECT_ROOT
from atlas.evaluation import evaluate_routing, load_cases, select_balanced_cases


class EvaluationCorpusTests(unittest.TestCase):
    def test_full_corpus_routes_as_expected(self):
        cases = load_cases(PROJECT_ROOT / "evals" / "cases.jsonl")
        self.assertEqual(len(cases), 60)
        results = evaluate_routing(cases, 0.55)
        self.assertTrue(all(result["passed"] for result in results))

    def test_short_live_sample_is_domain_balanced(self):
        cases = load_cases(PROJECT_ROOT / "evals" / "cases.jsonl")
        selected = select_balanced_cases(cases, 6)
        domains = [case.expected_domain for case in selected]
        self.assertEqual(domains.count("general"), 2)
        self.assertEqual(domains.count("code"), 2)
        self.assertEqual(domains.count("math"), 2)


if __name__ == "__main__":
    unittest.main()
