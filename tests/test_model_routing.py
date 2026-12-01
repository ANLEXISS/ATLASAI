import unittest

from atlas.model_routing import KnowledgeDomain, classify_domain, route_query


class ModelRoutingTests(unittest.TestCase):
    def test_routes_programming_in_french(self):
        self.assertIs(
            classify_domain("Écris une fonction Python pour trier cette liste"),
            KnowledgeDomain.CODE,
        )

    def test_routes_mathematics_in_french(self):
        self.assertIs(
            classify_domain("Résous cette équation avec une dérivée"),
            KnowledgeDomain.MATH,
        )

    def test_general_question_stays_general(self):
        self.assertIs(classify_domain("Explique-moi la photosynthèse"), KnowledgeDomain.GENERAL)

    def test_code_wins_for_programmatic_math(self):
        self.assertIs(
            classify_domain("Écris du code Python pour calculer une matrice"),
            KnowledgeDomain.CODE,
        )

    def test_explicit_prefix_is_removed_from_query(self):
        route = route_query("/math Résous 2 + 2")
        self.assertIs(route.domain, KnowledgeDomain.MATH)
        self.assertEqual(route.query, "Résous 2 + 2")
        self.assertEqual(route.confidence, 1.0)

    def test_ambiguous_everyday_function_is_general(self):
        self.assertIs(classify_domain("Quelle est la fonction du foie ?"), KnowledgeDomain.GENERAL)

    def test_routes_recursive_method_without_language_name(self):
        self.assertIs(classify_domain("Écris une méthode récursive"), KnowledgeDomain.CODE)

    def test_routes_gaussian_curve_as_mathematics(self):
        self.assertIs(classify_domain("Parle-moi de la courbe de Gauss"), KnowledgeDomain.MATH)


if __name__ == "__main__":
    unittest.main()
