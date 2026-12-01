"""Deterministic and explainable model-domain routing."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum


class KnowledgeDomain(Enum):
    GENERAL = "general"
    CODE = "code"
    MATH = "math"


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    domain: KnowledgeDomain
    confidence: float
    reason: str
    query: str


CODE_TERMS = {
    "algorithme",
    "api",
    "bash",
    "bug",
    "code",
    "coder",
    "compilateur",
    "compiler",
    "css",
    "debug",
    "docker",
    "git",
    "html",
    "java",
    "javascript",
    "linux",
    "programmation",
    "programmer",
    "python",
    "récursif",
    "récursive",
    "recursif",
    "recursive",
    "recursion",
    "récursion",
    "refactor",
    "rust",
    "script",
    "sql",
    "typescript",
}
MATH_TERMS = {
    "algebra",
    "algèbre",
    "calculate",
    "calcul",
    "dérivée",
    "derivative",
    "équation",
    "aire",
    "cercle",
    "déterminant",
    "écart",
    "equation",
    "equations",
    "équations",
    "geometry",
    "gauss",
    "gaussian",
    "gaussienne",
    "géométrie",
    "géométrique",
    "inéquation",
    "integral",
    "intégrale",
    "matrix",
    "matrice",
    "math",
    "mathématiques",
    "moyenne",
    "probability",
    "probabilité",
    "rayon",
    "statistique",
    "statistics",
    "theorem",
    "théorème",
}
EXPLICIT_PREFIXES = {
    "/general": KnowledgeDomain.GENERAL,
    "/général": KnowledgeDomain.GENERAL,
    "/code": KnowledgeDomain.CODE,
    "/math": KnowledgeDomain.MATH,
    "/maths": KnowledgeDomain.MATH,
}
CODE_PATTERNS = (
    (
        r"\b(?:écris|ecris|crée|cree|corrige|write|create|debug)\b.{0,30}"
        r"\b(?:programme|program|fonction|function|méthode|methode|method)\b"
    ),
    r"\b(?:fonction|function)\b.{0,20}\b(?:python|javascript|typescript|rust|java)\b",
)


def route_query(text: str, minimum_confidence: float = 0.55) -> RoutingDecision:
    stripped = text.strip()
    first, _, remainder = stripped.partition(" ")
    explicit = EXPLICIT_PREFIXES.get(first.casefold().rstrip(":"))
    if explicit is not None:
        return RoutingDecision(explicit, 1.0, "explicit prefix", remainder.strip() or stripped)

    words = set(re.findall(r"[\w+#]+", stripped.casefold(), flags=re.UNICODE))
    code_hits = words & CODE_TERMS
    code_pattern = any(re.search(pattern, stripped.casefold()) for pattern in CODE_PATTERNS)
    math_hits = words & MATH_TERMS
    formula = bool(re.search(r"(?:\d\s*[+*/^=]\s*\d|[∫∑√])", stripped))

    if (code_hits or code_pattern) and math_hits:
        decision = RoutingDecision(
            KnowledgeDomain.CODE,
            0.78,
            "mixed programming and mathematics request",
            stripped,
        )
    elif code_hits or code_pattern:
        confidence = min(0.95, 0.68 + 0.08 * len(code_hits) + (0.12 if code_pattern else 0))
        decision = RoutingDecision(KnowledgeDomain.CODE, confidence, "programming terms", stripped)
    elif math_hits or formula:
        confidence = min(0.95, 0.68 + 0.08 * len(math_hits) + (0.08 if formula else 0))
        decision = RoutingDecision(KnowledgeDomain.MATH, confidence, "mathematics terms", stripped)
    else:
        decision = RoutingDecision(KnowledgeDomain.GENERAL, 0.72, "no specialist signal", stripped)

    if decision.confidence < minimum_confidence:
        return RoutingDecision(
            KnowledgeDomain.GENERAL,
            decision.confidence,
            "low-confidence fallback",
            stripped,
        )
    return decision


def classify_domain(text: str) -> KnowledgeDomain:
    """Compatibility wrapper for callers that need only the selected domain."""
    return route_query(text).domain
