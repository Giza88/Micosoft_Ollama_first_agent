"""Gmail read-only access via OAuth2 installed-app flow."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from agent_framework import tool

_LOG = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def _require_google() -> tuple[Any, Any, Any, Any]:
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError(
            "Gmail requires optional packages: "
            "pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib",
        ) from exc
    return Request, Credentials, InstalledAppFlow, build


def _credentials_from_settings(settings: Any) -> Any:
    Request, Credentials, InstalledAppFlow, _build = _require_google()
    secrets = settings.gmail_client_secrets_path
    token_path = settings.gmail_token_path
    creds = None
    if token_path.is_file():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(creds.to_json(), encoding="utf-8")
        else:
            if not secrets.is_file():
                raise FileNotFoundError(
                    f"Gmail OAuth client file missing: {secrets}. "
                    "Download credentials.json from Google Cloud Console (Desktop OAuth client) "
                    "and set GMAIL_CLIENT_SECRETS_PATH.",
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(secrets), SCOPES)
            creds = flow.run_local_server(port=0)
            token_path.parent.mkdir(parents=True, exist_ok=True)
            token_path.write_text(creds.to_json(), encoding="utf-8")
    return creds


def _gmail_service(settings: Any) -> Any:
    _, _, _, build = _require_google()
    creds = _credentials_from_settings(settings)
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _parse_gmail_message(msg: dict[str, Any]) -> dict[str, Any]:
    headers_list = msg.get("payload", {}).get("headers", [])
    headers = {h.get("name", "").lower(): h.get("value", "") for h in headers_list}
    ts_ms = int(msg.get("internalDate", "0") or 0)
    if ts_ms:
        ts = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).isoformat()
    else:
        ts = headers.get("date", "")
    return {
        "sender": headers.get("from", ""),
        "subject": headers.get("subject", "(no subject)"),
        "snippet": (msg.get("snippet") or "").strip(),
        "timestamp": ts,
    }


def fetch_gmail_messages(settings: Any, count: int) -> list[dict[str, Any]]:
    """List up to ``count`` recent inbox messages (metadata + snippet)."""

    if count < 1:
        return []
    service = _gmail_service(settings)
    lst = (
        service.users()
        .messages()
        .list(userId="me", maxResults=count, labelIds=["INBOX"])
        .execute()
    )
    mids = [m["id"] for m in lst.get("messages", [])]
    out: list[dict[str, Any]] = []
    for mid in mids:
        msg = (
            service.users()
            .messages()
            .get(userId="me", id=mid, format="metadata", metadataHeaders=["From", "Subject", "Date"])
            .execute()
        )
        out.append(_parse_gmail_message(msg))
    _LOG.info("Fetched %d Gmail messages", len(out))
    return out


@tool(approval_mode="never_require")
def get_recent_gmail_emails(count: int) -> str:
    """Fetch recent Gmail inbox messages (read-only). Returns JSON: sender, subject, snippet, timestamp."""

    from agent.config import load_settings

    settings = load_settings()
    rows = fetch_gmail_messages(settings, count)
    return json.dumps(rows, ensure_ascii=False, indent=2)
