"""Google Calendar REST API v3 adapter with idempotent event upserts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

import httpx
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2 import service_account
from google.oauth2.credentials import Credentials as OAuthCredentials

from doc_sentinel.domain.audit import CalendarReminderEvent

CALENDAR_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


@dataclass(frozen=True)
class GoogleCalendarAuthConfig:
    """Supports either Service Account JSON or OAuth2 Refresh Token."""

    calendar_id: str = "primary"
    service_account_file: str = ""
    client_id: str = ""
    client_secret: str = ""
    refresh_token: str = ""


def resolve_google_access_token(cfg: GoogleCalendarAuthConfig) -> str:
    """Obtain a fresh OAuth2 access token from Service Account or Refresh Token."""
    if cfg.service_account_file:
        sa_path = Path(cfg.service_account_file)
        if not sa_path.exists():
            raise FileNotFoundError(f"Google Service Account file not found: {sa_path}")
        creds = service_account.Credentials.from_service_account_file(
            str(sa_path), scopes=CALENDAR_SCOPES
        )
        creds.refresh(GoogleAuthRequest())
        return str(creds.token)

    if cfg.client_id and cfg.client_secret and cfg.refresh_token:
        creds = OAuthCredentials(
            token=None,
            refresh_token=cfg.refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=cfg.client_id,
            client_secret=cfg.client_secret,
            scopes=CALENDAR_SCOPES,
        )
        creds.refresh(GoogleAuthRequest())
        return str(creds.token)

    raise RuntimeError(
        "Missing Google Calendar credentials. Set GOOGLE_SERVICE_ACCOUNT_FILE or "
        "GOOGLE_CLIENT_ID + GOOGLE_CLIENT_SECRET + GOOGLE_REFRESH_TOKEN in your workspace .env."
    )


class GoogleCalendarAdapter:
    """Creates or updates all-day compliance review reminders on Google Calendar."""

    BASE_URL = "https://www.googleapis.com/calendar/v3"

    def __init__(
        self,
        auth_config: GoogleCalendarAuthConfig,
        token_provider: Callable[[], str] | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self._auth = auth_config
        self._token_provider = token_provider or (lambda: resolve_google_access_token(self._auth))
        self._client = client

    def upsert_event(self, event: CalendarReminderEvent) -> str:
        token = self._token_provider()
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        cal_id = quote(self._auth.calendar_id, safe="")
        end_date = event.event_date + timedelta(days=1)

        payload = {
            "id": event.event_id,
            "summary": event.title,
            "description": event.description,
            "start": {"date": event.event_date.isoformat()},
            "end": {"date": end_date.isoformat()},
        }

        def _send(http: httpx.Client) -> str:
            create_url = f"{self.BASE_URL}/calendars/{cal_id}/events"
            resp = http.post(create_url, headers=headers, json=payload, timeout=15.0)
            if resp.status_code == 409:
                # Deterministic ID already exists: update in place cleanly.
                update_url = f"{create_url}/{event.event_id}"
                resp = http.put(update_url, headers=headers, json=payload, timeout=15.0)
            resp.raise_for_status()
            data = resp.json()
            return str(data.get("id", event.event_id))

        if self._client is not None:
            return _send(self._client)
        with httpx.Client() as http:
            return _send(http)
