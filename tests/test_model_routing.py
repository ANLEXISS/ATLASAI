import unittest

from atlas.model_routing import KnowledgeDomain, classify_domain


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


if __name__ == "__main__":
    unittest.main()
