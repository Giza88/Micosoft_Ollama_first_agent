"""Step 4 memory / persistence checks and optional live Ollama script.

Run the scripted flow (requires Ollama at http://localhost:11434)::

    python tests/test_memory.py

Pytest (unit tests always; integration skipped if Ollama is unreachable)::

    pytest tests/test_memory.py -s
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ollama_util import ollama_model_available, ollama_server_reachable

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_ROOT / "src"))

from agent.memory import user_memory_provider as user_memory_module
from agent.memory.history import AuditHistoryProvider, create_memory_store
from agent.memory.user_memory_provider import UserMemoryProvider
from agent_framework import AgentSession, Message, SessionContext


def test_extract_name_from_user_text() -> None:
    assert user_memory_module._extract_name_from_user_text("My name is Alice.") == "Alice"
    assert user_memory_module._extract_name_from_user_text("Hi, my name is Bob!") == "Bob"
    assert user_memory_module._extract_name_from_user_text("No name here") is None


@pytest.mark.asyncio
async def test_user_memory_before_run_injects_known_name() -> None:
    prov = UserMemoryProvider()
    session = AgentSession()
    ctx = SessionContext(session_id=session.session_id, input_messages=[])
    state = {"user_name": "Alice"}
    await prov.before_run(agent=MagicMock(), session=session, context=ctx, state=state)
    assert ctx.instructions
    assert "Alice" in ctx.instructions[0]
    assert "address them by name" in ctx.instructions[0]


@pytest.mark.asyncio
async def test_user_memory_before_run_prompts_when_unknown() -> None:
    prov = UserMemoryProvider()
    session = AgentSession()
    ctx = SessionContext(session_id=session.session_id, input_messages=[])
    state: dict = {}
    await prov.before_run(agent=MagicMock(), session=session, context=ctx, state=state)
    assert ctx.instructions
    assert "don't know" in ctx.instructions[0].lower()


@pytest.mark.asyncio
async def test_user_memory_after_run_persists_name() -> None:
    prov = UserMemoryProvider()
    session = AgentSession()
    ctx = SessionContext(
        session_id=session.session_id,
        input_messages=[Message("user", ["My name is Alice."])],
    )
    state: dict = {}
    await prov.after_run(agent=MagicMock(), session=session, context=ctx, state=state)
    assert state.get("user_name") == "Alice"


def test_audit_history_provider_config() -> None:
    audit = AuditHistoryProvider()
    assert audit.source_id == "audit"
    assert audit.load_messages is False
    assert audit.store_context_messages is True


def test_memory_store_loads_history() -> None:
    store = create_memory_store()
    assert store.load_messages is True


@pytest.mark.integration
@pytest.mark.asyncio
async def test_memory_flow_ollama() -> None:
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
    memory_store = create_memory_store()
    user_memory_provider = UserMemoryProvider()
    audit_store = AuditHistoryProvider()

    agent = Agent(
        client,
        name="MemoryAgent",
        instructions="You are a friendly assistant.",
        tools=[],
        context_providers=[memory_store, user_memory_provider, audit_store],
    )

    async with agent:
        session = agent.create_session()
        r1 = await agent.run(
            "Hello! What's the square root of 9?",
            session=session,
        )
        r2 = await agent.run("My name is Alice.", session=session)
        r3 = await agent.run("What is 2 + 2?", session=session)

    t1 = (r1.text or "").lower()
    t3 = (r3.text or "").lower()
    assert "name" in t1 or "call" in t1 or "what" in t1
    assert "alice" in t3
    um = session.state.get("user_memory", {})
    assert um.get("user_name") == "Alice"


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
    memory_store = create_memory_store()
    user_memory_provider = UserMemoryProvider()
    audit_store = AuditHistoryProvider()

    agent = Agent(
        client,
        name="MemoryAgent",
        instructions="You are a friendly assistant.",
        tools=[],
        context_providers=[memory_store, user_memory_provider, audit_store],
    )

    async with agent:
        session = agent.create_session()
        m1 = "Hello! What's the square root of 9?"
        m2 = "My name is Alice."
        m3 = "What is 2 + 2?"

        r1 = await agent.run(m1, session=session)
        r2 = await agent.run(m2, session=session)
        r3 = await agent.run(m3, session=session)

        t1 = (r1.text or "").strip()
        t2 = (r2.text or "").strip()
        t3 = (r3.text or "").strip()

        print("--- Turn 1 ---")
        print(f"User: {m1}")
        print(f"Agent: {t1}\n")
        print("--- Turn 2 ---")
        print(f"User: {m2}")
        print(f"Agent: {t2}\n")
        print("--- Turn 3 ---")
        print(f"User: {m3}")
        print(f"Agent: {t3}\n")

        um = session.state.get("user_memory", {})
        print(f'[Session State] session.state["user_memory"] = {um!r}')
        if um.get("user_name"):
            print(f"Stored user_name: {um['user_name']!r}")
        else:
            print("WARNING: user_name not found under user_memory")

        t1l = t1.lower()
        asks_name = "name" in t1l or "call you" in t1l
        turn3_ok = "alice" in t3.lower()
        print(f"Heuristic (turn 1 mentions name): {'PASS' if asks_name else 'WEAK'}")
        print(f"Heuristic (turn 3 uses Alice): {'PASS' if turn3_ok else 'FAIL'}")
        return 0 if turn3_ok else 1


if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    raise SystemExit(asyncio.run(_script_main()))
