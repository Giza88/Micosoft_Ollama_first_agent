"""Multi-turn conversation demo (Step 3) and optional integration check.

Run as a script (requires Ollama at http://localhost:11434)::

    python tests/test_multi_turn.py

Or with pytest (integration test is skipped if Ollama is unreachable)::

    pytest tests/test_multi_turn.py -s
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from ollama_util import ollama_model_available, ollama_server_reachable

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_ROOT / "src"))

from agent.session_manager import SessionManager


@pytest.mark.asyncio
async def test_session_manager_passes_session_to_agent_run() -> None:
    mock_session = MagicMock(session_id="test-session-id")
    mock_agent = MagicMock()
    mock_agent.create_session.return_value = mock_session
    mock_response = MagicMock()
    mock_response.text = "hello"
    mock_agent.run = AsyncMock(return_value=mock_response)

    mgr = SessionManager(mock_agent)
    mgr.create()
    out = await mgr.run("ping")

    assert out.text == "hello"
    mock_agent.create_session.assert_called_once()
    mock_agent.run.assert_awaited_once_with("ping", session=mock_session)


@pytest.mark.asyncio
async def test_session_manager_run_without_create_raises() -> None:
    mock_agent = MagicMock()
    mgr = SessionManager(mock_agent)
    with pytest.raises(RuntimeError, match="No active session"):
        await mgr.run("x")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_multi_turn_remembers_user_details() -> None:
    from dotenv import load_dotenv

    from agent.config import load_settings
    from agent_framework import Agent
    from agent_framework.ollama import OllamaChatClient

    load_dotenv(_ROOT / ".env")
    settings = load_settings()
    if not ollama_server_reachable(settings.ollama_host):
        pytest.skip(f"Ollama not reachable at {settings.ollama_host}")
    if not ollama_model_available(settings.ollama_host, settings.ollama_model):
        pytest.skip(f"Model {settings.ollama_model!r} not pulled; run: ollama pull {settings.ollama_model}")

    client = OllamaChatClient(
        host=settings.ollama_host,
        model_id=settings.ollama_model,
    )
    agent = Agent(
        client,
        name="ConversationAgent",
        instructions=(
            "You are a friendly assistant. Keep answers brief. "
            "Remember facts the user states about themselves."
        ),
        tools=[],
    )

    async with agent:
        session_mgr = SessionManager(agent)
        session_mgr.create()
        r1 = await session_mgr.run("My name is Alice and I love hiking.")
        r2 = await session_mgr.run("What do you remember about me?")
        t1 = (r1.text or "").strip()
        t2 = (r2.text or "").strip()
        assert t1
        assert t2
        mem = t2.lower()
        assert "alice" in mem and "hik" in mem, f"Expected name + hobby in turn 2; got: {t2!r}"


async def _script_main() -> int:
    from dotenv import load_dotenv

    from agent.config import load_settings
    from agent_framework import Agent
    from agent_framework.ollama import OllamaChatClient

    load_dotenv(_ROOT / ".env")
    settings = load_settings()
    if not ollama_server_reachable(settings.ollama_host):
        print(f"Start Ollama ({settings.ollama_host}) to run this script.", file=sys.stderr)
        return 2
    if not ollama_model_available(settings.ollama_host, settings.ollama_model):
        print(f"Pull the model: ollama pull {settings.ollama_model}", file=sys.stderr)
        return 2

    client = OllamaChatClient(
        host=settings.ollama_host,
        model_id=settings.ollama_model,
    )
    agent = Agent(
        client,
        name="ConversationAgent",
        instructions=(
            "You are a friendly assistant. Keep answers brief. "
            "Remember facts the user states about themselves."
        ),
        tools=[],
    )

    async with agent:
        mgr = SessionManager(agent)
        mgr.create()

        m1 = "My name is Alice and I love hiking."
        m2 = "What do you remember about me?"

        r1 = await mgr.run(m1)
        r2 = await mgr.run(m2)

        t1 = (r1.text or "").strip()
        t2 = (r2.text or "").strip()

        print("--- Turn 1 ---")
        print(f"User: {m1}")
        print(f"Agent: {t1}\n")
        print("--- Turn 2 ---")
        print(f"User: {m2}")
        print(f"Agent: {t2}\n")

        ok = "alice" in t2.lower() and "hik" in t2.lower()
        print(f"Memory check (name + hobby in turn 2): {'PASS' if ok else 'FAIL'}")
        return 0 if ok else 1


if __name__ == "__main__":
    logging_cfg = __import__("logging")
    logging_cfg.basicConfig(level=logging_cfg.INFO, format="%(message)s")
    raise SystemExit(asyncio.run(_script_main()))
