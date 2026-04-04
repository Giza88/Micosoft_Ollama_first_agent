"""Microsoft 365 / Outlook mail via Microsoft Graph (device code flow)."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from agent_framework import tool

_LOG = logging.getLogger(__name__)

GRAPH_MESSAGES = "https://graph.microsoft.com/v1.0/me/messages"
# Mail.Read + minimal profile for token
SCOPES = ["Mail.Read"]


def _require_msal() -> Any:
    try:
        import msal
    except ImportError as exc:
        raise RuntimeError(
            "Outlook requires msal: pip install msal",
        ) from exc
    return msal


def _public_app(settings: Any) -> Any:
    msal = _require_msal()
    if not settings.outlook_client_id:
        raise OSError(
            "OUTLOOK_CLIENT_ID is not set. Create an app registration in Azure Portal "
            "(public client / native redirect) and add Mail.Read delegated permission.",
        )
    cache = msal.SerializableTokenCache()
    cache_path = settings.outlook_token_cache_path
    if cache_path.is_file():
        try:
            cache.deserialize(cache_path.read_bytes().decode("utf-8"))
        except (OSError, ValueError) as exc:
            _LOG.warning("Could not deserialize MSAL cache: %s", exc)
    return msal.PublicClientApplication(
        settings.outlook_client_id.strip(),
        authority="https://login.microsoftonline.com/common",
        token_cache=cache,
    )


def _persist_msal_cache(app: Any, settings: Any) -> None:
    cache = app.token_cache
    if cache is not None and getattr(cache, "has_state_changed", False):
        settings.outlook_token_cache_path.parent.mkdir(parents=True, exist_ok=True)
        settings.outlook_token_cache_path.write_text(cache.serialize(), encoding="utf-8")


def _acquire_token(settings: Any) -> str:
    _require_msal()
    app = _public_app(settings)
    accounts = app.get_accounts()
    result = None
    if accounts:
        result = app.acquire_token_silent(SCOPES, account=accounts[0])
    if not result:
        flow = app.initiate_device_flow(scopes=SCOPES)
        if "user_code" not in flow:
            raise RuntimeError("Failed to create device flow: " + json.dumps(flow, indent=2))
        print(flow["message"])
        result = app.acquire_token_by_device_flow(flow)
    _persist_msal_cache(app, settings)
    if not result or "access_token" not in result:
        err = (result or {}).get("error_description") or (result or {}).get("error") or "unknown"
        raise RuntimeError(f"Outlook authentication failed: {err}")
    return str(result["access_token"])


def fetch_outlook_messages(settings: Any, count: int) -> list[dict[str, Any]]:
    """List recent messages from the signed-in user's mailbox."""

    if count < 1:
        return []
    token = _acquire_token(settings)
    headers = {"Authorization": f"Bearer {token}"}
    params = {
        "$top": str(count),
        "$orderby": "receivedDateTime desc",
        "$select": "subject,from,bodyPreview,receivedDateTime",
    }
    with httpx.Client(timeout=60.0) as client:
        r = client.get(GRAPH_MESSAGES, headers=headers, params=params)
        r.raise_for_status()
        data = r.json()
    items = data.get("value", [])
    out: list[dict[str, Any]] = []
    for it in items:
        frm = it.get("from") or {}
        addr = frm.get("emailAddress") or {}
        sender = addr.get("address") or addr.get("name") or ""
        out.append(
            {
                "sender": sender,
                "subject": it.get("subject") or "(no subject)",
                "snippet": (it.get("bodyPreview") or "").strip(),
                "timestamp": it.get("receivedDateTime") or "",
            }
        )
    _LOG.info("Fetched %d Outlook messages", len(out))
    return out


@tool(approval_mode="never_require")
def get_recent_outlook_emails(count: int) -> str:
    """Fetch recent Outlook / Microsoft 365 emails via Graph. Returns JSON: sender, subject, snippet, timestamp."""

    from agent.config import load_settings

    settings = load_settings()
    rows = fetch_outlook_messages(settings, count)
    return json.dumps(rows, ensure_ascii=False, indent=2)
