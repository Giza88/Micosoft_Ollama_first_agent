"""Azure Durable Functions host for the starter agent (Microsoft Learn Step 6).

Exposes ``app`` for the Python v2 programming model. Run from this directory::

    cd src/host && func start

Uses a local `Ollama <https://ollama.com/>`_ server (no cloud API key). Set ``OLLAMA_MODEL``
and optionally ``OLLAMA_HOST`` in ``local.settings.json`` or ``.env`` (see :func:`agent.config.load_settings`).
"""

from __future__ import annotations

import logging
import os
import traceback
from collections.abc import Callable
from typing import TypeVar

from dotenv import load_dotenv

from agent.config import load_settings
from agent.handlers import get_agent_middleware
from agent.handlers.event_handler import log_structured
from agent.memory.history import AuditHistoryProvider, create_memory_store
from agent.memory.user_memory_provider import UserMemoryProvider
from agent.tools import load_function_tools
from agent.tools.system_status import get_system_status
from agent.tools.weather_tool import get_weather

from agent_framework import Agent
from agent_framework.azure import AgentFunctionApp
from agent_framework.ollama import OllamaChatClient

load_dotenv()

_LOG = logging.getLogger(__name__)

# HTTP route: /api/agents/{HOST_AGENT_NAME}/run — override via env if needed.
HOST_AGENT_NAME = os.environ.get("HOST_AGENT_NAME", "StarterAgent")

TAgent = TypeVar("TAgent")


def _agent_instructions() -> str:
    return (
        "You are a helpful assistant running on Azure Functions (durable host). "
        "Use tools when they improve answers. "
        "You have: get_utc_time, dummy_search, get_system_info, get_system_status, "
        "get_weather, read_agent_file / write_agent_file (workspace files), "
        "plus any MCP tools if configured."
    )


def _create_agent() -> Agent:
    """Build the same style of agent as ``agent.main`` (Ollama client + tools + providers)."""

    log_structured(
        _LOG,
        logging.INFO,
        "hosting_create_agent_start",
        agent_name=HOST_AGENT_NAME,
    )
    try:
        settings = load_settings()
        settings.agent_files_root.mkdir(parents=True, exist_ok=True)

        client = OllamaChatClient(
            host=settings.ollama_host,
            model_id=settings.ollama_model,
        )
        function_tools = [*load_function_tools(settings), get_weather, get_system_status]
        memory_store = create_memory_store()
        user_memory_provider = UserMemoryProvider()
        audit_store = AuditHistoryProvider()
        context_providers = [memory_store, user_memory_provider, audit_store]
        middleware = list(get_agent_middleware(settings))

        agent = Agent(
            client,
            name=HOST_AGENT_NAME,
            instructions=_agent_instructions(),
            tools=function_tools,
            middleware=middleware,
            context_providers=context_providers,
        )
        log_structured(
            _LOG,
            logging.INFO,
            "hosting_create_agent_success",
            agent_name=HOST_AGENT_NAME,
            ollama_model=settings.ollama_model,
            ollama_host=settings.ollama_host,
        )
        return agent
    except Exception as exc:
        log_structured(
            _LOG,
            logging.ERROR,
            "hosting_create_agent_error",
            agent_name=HOST_AGENT_NAME,
            error=str(exc),
            stack_trace=traceback.format_exc(),
        )
        raise


def register_agent(
    app: AgentFunctionApp,
    agent_name: str,
    factory: Callable[[], TAgent],
) -> None:
    """Learn-style registration: validate ``Agent.name`` then :meth:`AgentFunctionApp.add_agent`."""

    agent = factory()
    current = getattr(agent, "name", None)
    if current != agent_name:
        raise ValueError(
            f"register_agent({agent_name!r}): factory returned agent with name={current!r}. "
            f"Use Agent(..., name={agent_name!r}) or set HOST_AGENT_NAME.",
        )
    app.add_agent(agent)


app = AgentFunctionApp()
try:
    register_agent(app, HOST_AGENT_NAME, _create_agent)
except Exception:
    _LOG.exception("hosting_register_agent_failed")
    raise
log_structured(
    _LOG,
    logging.INFO,
    "hosting_function_app_ready",
    agent_name=HOST_AGENT_NAME,
    message="AgentFunctionApp initialized and agent registered (Ollama)",
)
