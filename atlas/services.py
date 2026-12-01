"""Network and persistence adapters used by the assistant."""

from __future__ import annotations

import json
import smtplib
from dataclasses import dataclass
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class SearchResult:
    url: str
    title: str
    snippet: str


def wikipedia_summary(query: str, language: str = "en") -> dict[str, str] | None:
    """Return a grounded introduction through MediaWiki's public JSON API."""
    import requests

    language = language.casefold().strip()
    if language not in {"de", "en", "es", "fr", "it", "pt"}:
        language = "en"
    try:
        response = requests.get(
            f"https://{language}.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": query,
                "gsrlimit": 1,
                "prop": "extracts|info",
                "exintro": 1,
                "explaintext": 1,
                "inprop": "url",
                "format": "json",
                "formatversion": 2,
            },
            headers={"User-Agent": "AtlasAssistant/0.6 (local desktop assistant)"},
            timeout=8,
        )
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", [])
    except (requests.RequestException, TypeError, ValueError):
        return None
    if not pages:
        return None
    page = pages[0]
    extract = str(page.get("extract") or "").strip()
    if not extract:
        return None
    return {
        "title": str(page.get("title") or query),
        "summary": extract[:4_000],
        "url": str(page.get("fullurl") or ""),
        "language": language,
    }


def web_search(query: str, limit: int = 5, timeout: float = 8.0) -> list[SearchResult]:
    import requests
    from bs4 import BeautifulSoup
    from googlesearch import search

    results: list[SearchResult] = []
    for url in search(query, num_results=limit, lang="en"):
        title = "No title"
        snippet = "No description available"
        try:
            response = requests.get(
                url,
                timeout=timeout,
                headers={"User-Agent": "AtlasAssistant/0.2"},
            )
            response.raise_for_status()
            soup = BeautifulSoup(response.content, "html.parser")
            if soup.title and soup.title.string:
                title = soup.title.string.strip()
            paragraph = soup.find("p")
            if paragraph:
                snippet = paragraph.get_text(" ", strip=True)[:500]
        except requests.RequestException:
            pass
        results.append(SearchResult(url=url, title=title, snippet=snippet))
    return results


def load_contacts(path: Path) -> dict[str, str]:
    with path.open(encoding="utf-8") as handle:
        raw: Any = json.load(handle)
    if not isinstance(raw, dict):
        raise ValueError("Contacts file must contain a JSON object")
    return {str(name).casefold(): str(address) for name, address in raw.items()}


@dataclass(slots=True)
class EmailService:
    sender: str
    password: str
    contacts_path: Path
    host: str = "smtp.gmail.com"
    port: int = 465

    def resolve_recipient(self, name: str) -> str | None:
        return load_contacts(self.contacts_path).get(name.casefold().strip())

    def send(self, recipient: str, subject: str, body: str) -> None:
        message = MIMEText(body)
        message["Subject"] = subject
        message["From"] = self.sender
        message["To"] = recipient
        with smtplib.SMTP_SSL(self.host, self.port, timeout=15) as smtp:
            smtp.login(self.sender, self.password)
            smtp.send_message(message)
