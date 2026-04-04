"""Tests for email fetch helpers and summarization workflow (mocked APIs)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agent.config import Settings


def _minimal_settings(tmp_path: Path) -> Settings:
    root = tmp_path / "agent_data"
    root.mkdir(parents=True, exist_ok=True)
    return Settings(
        llm_provider="ollama",
        ollama_model="llama3.1",
        ollama_host="http://localhost:11434",
        openai_api_key=None,
        openai_model_id="gpt-4o-mini",
        log_level="INFO",
        mcp_server_url=None,
        mcp_server_label="remote_mcp",
        mcp_authorization_header=None,
        mcp_api_key=None,
        mcp_max_reconnect_attempts=2,
        mcp_reconnect_delay_seconds=1.0,
        firestore_project_id=None,
        agent_startup_prompt=None,
        agent_files_root=root,
        email_provider="gmail",
        gmail_client_secrets_path=root / "c" / "s.json",
        gmail_token_path=root / "c" / "t.json",
        outlook_client_id=None,
        outlook_token_cache_path=root / "c" / "o.bin",
        email_summarization_count=5,
    )


@pytest.mark.asyncio
async def test_run_email_summarization_workflow_uses_gmail_and_llm(
    tmp_path: Path,
) -> None:
    settings = _minimal_settings(tmp_path)
    sample = [
        {
            "sender": "alice@example.com",
            "subject": "Project",
            "snippet": "Please review by Friday",
            "timestamp": "2026-04-01T12:00:00+00:00",
        }
    ]

    mock_resp = MagicMock()
    mock_resp.text = "## Overview\nOne email.\n## Tasks\n- Review by Friday."

    mock_agent = MagicMock()
    mock_agent.__aenter__ = AsyncMock(return_value=mock_agent)
    mock_agent.__aexit__ = AsyncMock(return_value=None)
    mock_agent.run = AsyncMock(return_value=mock_resp)

    with patch(
        "agent.workflows.email_summarization_workflow.fetch_gmail_messages",
        return_value=sample,
    ) as mock_gmail:
        with patch(
            "agent.workflows.email_summarization_workflow.fetch_outlook_messages",
            return_value=[],
        ) as mock_outlook:
            with patch(
                "agent.workflows.email_summarization_workflow.build_chat_client",
                return_value=MagicMock(),
            ):
                with patch(
                    "agent.workflows.email_summarization_workflow.Agent",
                    return_value=mock_agent,
                ):
                    from agent.workflows.email_summarization_workflow import (
                        run_email_summarization_workflow,
                    )

                    out = await run_email_summarization_workflow(settings)

    mock_gmail.assert_called_once()
    mock_outlook.assert_not_called()
    assert "Overview" in out
    assert mock_agent.run.called


def test_fetch_gmail_messages_parses_list(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    settings = _minimal_settings(tmp_path)

    class FakeListExec:
        def execute(self):
            return {"messages": [{"id": "m1"}]}

    class FakeGetExec:
        def execute(self):
            return {
                "id": "m1",
                "snippet": "hello world",
                "internalDate": "1712000000000",
                "payload": {
                    "headers": [
                        {"name": "From", "value": "Bob <bob@test.com>"},
                        {"name": "Subject", "value": "Hi"},
                    ]
                },
            }

    class FakeMessages:
        def list(self, **kwargs):
            return FakeListExec()

        def get(self, **kwargs):
            return FakeGetExec()

    class FakeUsers:
        def messages(self):
            return FakeMessages()

    class FakeService:
        def users(self):
            return FakeUsers()

    monkeypatch.setattr(
        "agent.tools.email.gmail_tool._gmail_service",
        lambda s: FakeService(),
    )

    from agent.tools.email.gmail_tool import fetch_gmail_messages

    rows = fetch_gmail_messages(settings, 3)
    assert len(rows) == 1
    assert "bob@test.com" in rows[0]["sender"].lower() or "bob" in rows[0]["sender"].lower()
    assert rows[0]["subject"] == "Hi"
    assert rows[0]["snippet"] == "hello world"


def test_fetch_outlook_messages_parses_graph_json(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    settings = replace(
        _minimal_settings(tmp_path),
        email_provider="outlook",
        outlook_client_id="test-client-id",
    )

    graph_json = {
        "value": [
            {
                "subject": "S1",
                "bodyPreview": "Preview text",
                "receivedDateTime": "2026-04-01T10:00:00Z",
                "from": {"emailAddress": {"address": "c@d.com", "name": "Carol"}},
            }
        ]
    }

    monkeypatch.setattr(
        "agent.tools.email.outlook_tool._acquire_token",
        lambda s: "fake-token",
    )

    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            return None

        def json(self):
            return graph_json

    class FakeClient:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return None

        def get(self, url, **kwargs):
            return FakeResponse()

    monkeypatch.setattr("agent.tools.email.outlook_tool.httpx.Client", lambda **k: FakeClient())

    from agent.tools.email.outlook_tool import fetch_outlook_messages

    rows = fetch_outlook_messages(settings, 5)
    assert len(rows) == 1
    assert rows[0]["subject"] == "S1"
    assert "c@d.com" in rows[0]["sender"]


def test_important_sender_memory_sorts_by_weight(tmp_path: Path) -> None:
    from agent.memory.important_sender_memory import ImportantSenderMemory

    p = tmp_path / "mem.json"
    mem = ImportantSenderMemory(p)
    mem.record_sender_interaction("a@x.com", weight=5)
    mem.record_sender_interaction("b@x.com", weight=1)
    emails = [
        {"sender": "b@x.com", "subject": "B", "snippet": "", "timestamp": "t2"},
        {"sender": "a@x.com", "subject": "A", "snippet": "", "timestamp": "t1"},
    ]
    ranked = mem.sort_by_priority(emails)
    assert ranked[0]["sender"].startswith("a@") or "a@" in ranked[0]["sender"]
