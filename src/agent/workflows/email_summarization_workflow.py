"""Fetch recent mail, prioritize by ImportantSenderMemory, summarize with the configured LLM."""

from __future__ import annotations

import json
import logging
from typing import Any

from agent.config import Settings
from agent.llm_client import build_chat_client
from agent.memory.important_sender_memory import ImportantSenderMemory
from agent.tools.email.gmail_tool import fetch_gmail_messages
from agent.tools.email.outlook_tool import fetch_outlook_messages
from agent_framework import Agent

_LOG = logging.getLogger(__name__)


def _collect_emails(settings: Settings) -> list[dict[str, Any]]:
    n = settings.email_summarization_count
    provider = settings.email_provider
    rows: list[dict[str, Any]] = []
    if provider in ("gmail", "both"):
        rows.extend(fetch_gmail_messages(settings, n))
    if provider in ("outlook", "both"):
        rows.extend(fetch_outlook_messages(settings, n))
    return rows


async def run_email_summarization_workflow(settings: Settings) -> str:
    """Fetch mail for the configured provider(s), apply sender priority, return an LLM summary."""

    mem_path = settings.agent_files_root / "important_senders.json"
    important = ImportantSenderMemory(mem_path)

    try:
        emails = _collect_emails(settings)
    except Exception as exc:
        _LOG.exception("Email fetch failed")
        return (
            f"Could not fetch emails: {exc}\n"
            "Check EMAIL_PROVIDER, credentials, and README authentication steps."
        )

    if not emails:
        return (
            "No emails returned. Set EMAIL_PROVIDER to gmail, outlook, or both, "
            "complete OAuth, and ensure your inbox has messages."
        )

    important.record_batch([str(e.get("sender") or "") for e in emails])
    ranked = important.sort_by_priority(emails)

    client = build_chat_client(settings)
    blob = json.dumps(ranked, ensure_ascii=False, indent=2)
    instructions = (
        "You are a personal email triage assistant. Summarize the following emails for the user. "
        "Use Markdown with sections: ## Overview, ## Per-email notes, ## Tasks & action items, "
        "## Deadlines, ## Important senders to watch. "
        "Extract concrete tasks and any dates mentioned. Be concise."
    )
    user_prompt = (
        "Here are emails as JSON (sender, subject, snippet, timestamp). "
        "Higher-priority senders appear first.\n\n"
        f"{blob}"
    )

    agent = Agent(
        client,
        name="EmailSummarizer",
        instructions=instructions,
        tools=[],
    )
    async with agent:
        response = await agent.run(user_prompt)
    text = (response.text or "").strip()
    _LOG.info("Email summarization produced %d chars", len(text))
    return text
