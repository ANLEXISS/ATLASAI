"""Deterministic routing between general, code, and mathematics models."""

from __future__ import annotations

from enum import Enum
import re


class KnowledgeDomain(Enum):
    GENERAL = "general"
    CODE = "code"
    MATH = "math"


CODE_TERMS = {
    "algorithme", "api", "bash", "bug", "code", "coder", "compiler", "css", "debug",
    "docker", "fonction", "function", "git", "html", "java", "javascript", "linux",
    "program", "programmation", "programme", "programmer", "python", "refactor", "rust",
    "script", "sql", "typescript",
}
MATH_TERMS = {
    "algebra", "algèbre", "calculate", "calcul", "dérivée", "derivative", "équation",
    "equation", "geometry", "géométrie", "integral", "intégrale", "matrix", "matrice",
    "math", "mathématiques", "probability", "probabilité", "statistique", "statistics",
    "theorem", "théorème",
}


def classify_domain(text: str) -> KnowledgeDomain:
    words = set(re.findall(r"[\w+#.-]+", text.casefold(), flags=re.UNICODE))
    if words & CODE_TERMS:
        return KnowledgeDomain.CODE
    if words & MATH_TERMS or re.search(r"(?:\d\s*[+*/^=]\s*\d|[∫∑√])", text):
        return KnowledgeDomain.MATH
    return KnowledgeDomain.GENERAL
