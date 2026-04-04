"""Email provider tools (Gmail OAuth2, Outlook / Graph device code)."""

from __future__ import annotations

from collections.abc import Sequence

from agent_framework import ToolTypes

from agent.config import Settings
from agent.tools.email.gmail_tool import get_recent_gmail_emails
from agent.tools.email.outlook_tool import get_recent_outlook_emails


def load_email_tools(settings: Settings) -> Sequence[ToolTypes]:
    """Return email tools based on ``EMAIL_PROVIDER`` (``gmail``, ``outlook``, ``both``, or ``none``)."""

    p = settings.email_provider
    tools: list[ToolTypes] = []
    if p in ("gmail", "both"):
        tools.append(get_recent_gmail_emails)
    if p in ("outlook", "both"):
        tools.append(get_recent_outlook_emails)
    return tools
