"""Small, safe function tools for local testing and extension examples."""

from __future__ import annotations

from datetime import datetime, timezone

from agent_framework import tool


@tool(approval_mode="never_require")
def get_utc_time() -> str:
    """Return the current time in UTC as an ISO 8601 string.

    The model can call this when the user asks for the current time.
    """

    return datetime.now(timezone.utc).isoformat()
