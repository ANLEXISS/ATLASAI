"""Least-privilege Google Workspace API adapter for local Atlas tools."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any


SCOPES = (
    "https://www.googleapis.com/auth/drive.metadata.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/contacts.readonly",
)


class GoogleWorkspace:
    def __init__(self, credentials_path: Path, token_path: Path):
        self.credentials_path = credentials_path
        self.token_path = token_path
        self._credentials = None
        self._services: dict[str, Any] = {}

    def _authorize(self):
        if self._credentials is not None:
            return self._credentials
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
        except ImportError as error:
            raise RuntimeError("Install Atlas with the google extra: pip install -e '.[google]'") from error

        credentials = None
        if self.token_path.exists():
            credentials = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)
        if credentials and credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
        if not credentials or not credentials.valid:
            if not self.credentials_path.exists():
                raise RuntimeError(f"Google OAuth client file not found: {self.credentials_path}")
            flow = InstalledAppFlow.from_client_secrets_file(str(self.credentials_path), SCOPES)
            credentials = flow.run_local_server(port=0)
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        self.token_path.write_text(credentials.to_json(), encoding="utf-8")
        self.token_path.chmod(0o600)
        self._credentials = credentials
        return credentials

    def _service(self, name: str, version: str):
        key = f"{name}:{version}"
        if key not in self._services:
            try:
                from googleapiclient.discovery import build
            except ImportError as error:
                message = "Install Atlas with the google extra: pip install -e '.[google]'"
                raise RuntimeError(message) from error
            self._services[key] = build(name, version, credentials=self._authorize(), cache_discovery=False)
        return self._services[key]

    def drive_search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        escaped = query.replace("\\", "\\\\").replace("'", "\\'")
        expression = f"trashed = false and (name contains '{escaped}' or fullText contains '{escaped}')"
        response = (
            self._service("drive", "v3")
            .files()
            .list(
                q=expression,
                pageSize=limit,
                orderBy="modifiedTime desc",
                fields="files(id,name,mimeType,modifiedTime,webViewLink)",
            )
            .execute()
        )
        return list(response.get("files", []))

    def sheets_read(self, spreadsheet_id: str, cell_range: str) -> dict[str, Any]:
        return (
            self._service("sheets", "v4")
            .spreadsheets()
            .values()
            .get(spreadsheetId=spreadsheet_id, range=cell_range)
            .execute()
        )

    def sheets_update(self, spreadsheet_id: str, cell_range: str, values: list[list[Any]]) -> dict[str, Any]:
        return (
            self._service("sheets", "v4")
            .spreadsheets()
            .values()
            .update(
                spreadsheetId=spreadsheet_id,
                range=cell_range,
                valueInputOption="USER_ENTERED",
                body={"values": values},
            )
            .execute()
        )

    def calendar_list(self, time_min: str, time_max: str, limit: int = 10) -> list[dict[str, Any]]:
        response = (
            self._service("calendar", "v3")
            .events()
            .list(
                calendarId="primary",
                timeMin=time_min,
                timeMax=time_max,
                maxResults=limit,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        fields = ("id", "summary", "description", "location", "start", "end", "htmlLink")
        return [
            {field: event[field] for field in fields if field in event}
            for event in response.get("items", [])
        ]

    def calendar_create(
        self,
        summary: str,
        start: str,
        end: str,
        time_zone: str,
        description: str = "",
    ) -> dict[str, Any]:
        if datetime.fromisoformat(end) <= datetime.fromisoformat(start):
            raise ValueError("Calendar event end must be after its start")
        body = {
            "summary": summary,
            "description": description,
            "start": {"dateTime": start, "timeZone": time_zone},
            "end": {"dateTime": end, "timeZone": time_zone},
        }
        event = (
            self._service("calendar", "v3")
            .events()
            .insert(calendarId="primary", body=body, sendUpdates="none")
            .execute()
        )
        return {key: event[key] for key in ("id", "summary", "start", "end", "htmlLink") if key in event}

    def contacts_search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        response = (
            self._service("people", "v1")
            .people()
            .connections()
            .list(resourceName="people/me", pageSize=1000, personFields="names,emailAddresses")
            .execute()
        )
        needle = query.casefold()
        matches = []
        for person in response.get("connections", []):
            names = [item.get("displayName", "") for item in person.get("names", [])]
            emails = [item.get("value", "") for item in person.get("emailAddresses", [])]
            if needle in " ".join(names + emails).casefold():
                matches.append({"names": names, "emails": emails})
                if len(matches) >= limit:
                    break
        return matches
