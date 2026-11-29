"""Network and persistence adapters used by the assistant."""

from __future__ import annotations

from dataclasses import dataclass
from email.mime.text import MIMEText
import json
from pathlib import Path
import smtplib
from typing import Any


@dataclass(frozen=True, slots=True)
class SearchResult:
    url: str
    title: str
    snippet: str


def wikipedia_summary(query: str, language: str = "en") -> str | None:
    import wikipediaapi

    wiki = wikipediaapi.Wikipedia(
        user_agent="AtlasAssistant/0.2 (local desktop assistant)",
        language=language,
    )
    page = wiki.page(query)
    return page.summary[:500] if page.exists() else None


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
