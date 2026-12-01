"""Fail-closed checks for profile-based answer rewriting."""

from __future__ import annotations

import re
from dataclasses import dataclass

URL_PATTERN = re.compile(r"https?://[^\s)>]+", re.IGNORECASE)
NUMBER_PATTERN = re.compile(r"(?<!\w)[+-]?(?:\d+[.,]?\d*|[.,]\d+)(?:[%°]|\s?(?:GiB|GB|MiB|MB))?", re.I)
CAUTION_TERMS = ("not ", "never", "must", "warning", "attention", "ne pas", "jamais", "doit")


@dataclass(frozen=True, slots=True)
class FidelityResult:
    accepted: bool
    reason: str


def verify_rewrite(original: str, rewritten: str) -> FidelityResult:
    if not rewritten.strip():
        return FidelityResult(False, "empty rewrite")
    if "```" in original or "```" in rewritten:
        return FidelityResult(False, "code blocks are not rewritten")

    if set(URL_PATTERN.findall(original)) != set(URL_PATTERN.findall(rewritten)):
        return FidelityResult(False, "URL changed")
    if set(NUMBER_PATTERN.findall(original)) != set(NUMBER_PATTERN.findall(rewritten)):
        return FidelityResult(False, "number or unit changed")

    original_folded = original.casefold()
    rewritten_folded = rewritten.casefold()
    for term in CAUTION_TERMS:
        if term in original_folded and term not in rewritten_folded:
            return FidelityResult(False, f"caution marker removed: {term.strip()}")
    return FidelityResult(True, "protected facts preserved")
