"""Entry point: configure logging, load settings, build the chat client and agent, run the loop.

Architecture (modular extension points):
- **Tools** — :func:`agent.tools.load_function_tools` plus optional MCP tools assembled here.
- **Handlers (middleware)** — :func:`agent.handlers.get_agent_middleware` registers chat + tool layers.
- **Events** — :class:`agent.handlers.EventHooks` for app-level lifecycle (optional, testable).

See Microsoft Learn: https://learn.microsoft.com/en-us/agent-framework/
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from contextlib import AsyncExitStack, suppress

from dotenv import load_dotenv
from httpx import AsyncClient

from agent.config import Settings, describe_config_status, load_settings
from agent.handlers import (
    MIDDLEWARE_CHAIN_LABELS,
    EventHooks,
    StartupContext,
    default_event_hooks,
    emit,
    get_agent_middleware,
    log_structured,
    render_startup_banner,
)
from agent.handlers.error_handler import log_exception
from agent.memory.history import AuditHistoryProvider, create_memory_store
from agent.memory.user_memory_provider import UserMemoryProvider
from agent.mcp_client import AgentWithMCP, MCPClient, format_tool_names
from agent.session_manager import SessionManager
from agent.workflows.runner import run_workflow_and_print
from agent.workflows.email_summarization_workflow import run_email_summarization_workflow
from agent.tools import load_function_tools
from agent.tools.email import load_email_tools
from agent.tools.registry import list_tool_labels
from agent.tools.system_status import get_system_status
from agent.tools.weather_tool import get_weather
from agent.llm_client import build_chat_client
from agent.memory.important_sender_memory import ImportantSenderMemory

# Microsoft Agent Framework
from agent_framework import Agent, MCPStreamableHTTPTool

AGENT_DISPLAY_NAME = "StarterAgent (Microsoft Agent Framework)"


def _configure_logging(level_name: str) -> None:
    """Configure the root logger once; tune formatters/handlers for log aggregation here."""

    level = getattr(logging, level_name.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


def _agent_instructions(settings: Settings) -> str:
    """System instructions; keep tool names aligned with :mod:`agent.tools`."""

    base = (
        "You are a helpful personal automation assistant. Use tools when they improve accuracy. "
        "You have: get_utc_time (current UTC time), dummy_search (placeholder search), "
        "get_system_info (OS/Python/CWD), get_system_status (OS, Python version, uptime), "
        "get_weather (simulated weather by location), read_agent_file / write_agent_file "
        "(sandboxed files under the configured workspace only). "
        "If MCP_SERVER_URL is set, remote MCP tools may also appear in your tool list; "
        "use them when appropriate."
    )
    if settings.email_provider != "none":
        base += (
            " Email: you may have get_recent_gmail_emails and/or get_recent_outlook_emails "
            "(JSON lists with sender, subject, snippet, timestamp) depending on EMAIL_PROVIDER."
        )
    return base


async def _run_turn(
    agent: AgentWithMCP,
    user_line: str,
    *,
    use_session: bool,
) -> str:
    """Execute one model turn; uses :attr:`Agent.session` when multi-turn is enabled."""

    session_mgr = getattr(agent, "session", None)
    if use_session and session_mgr is not None:
        response = await session_mgr.run(user_line)
    else:
        response = await agent.run(user_line)
    return response.text or ""


async def _run_session(agent: AgentWithMCP, settings: Settings, hooks: EventHooks) -> None:
    """Conversational loop — swap for HTTP/SSE, queues, or workflow triggers."""

    log = logging.getLogger(__name__)
    use_session = getattr(agent, "session", None) is not None

    if settings.agent_startup_prompt:
        log.info("Running startup prompt from AGENT_STARTUP_PROMPT.")
        await emit(hooks.on_user_turn_start, settings.agent_startup_prompt)
        try:
            text = await _run_turn(
                agent,
                settings.agent_startup_prompt,
                use_session=use_session,
            )
        except Exception as exc:
            log_exception(log, exc, phase="agent.run", mode="startup_prompt")
            print("Agent error during startup prompt; see logs.")
            return
        print(text)
        await emit(hooks.on_user_turn_end, settings.agent_startup_prompt, text[:500])
        return

    log.info("Interactive mode — type /exit or /quit to stop.")
    while True:
        try:
            user_line = input("You: ").strip()
        except EOFError:
            print()
            break
        if not user_line:
            continue
        if user_line.lower() in {"/exit", "/quit"}:
            break

        await emit(hooks.on_user_turn_start, user_line)
        try:
            text = await _run_turn(agent, user_line, use_session=use_session)
        except Exception as exc:
            log_exception(log, exc, phase="agent.run", mode="interactive")
            print("Agent error; see logs.")
            continue

        print(f"Agent: {text}")
        await emit(hooks.on_user_turn_end, user_line, text[:500])


async def _async_main(settings: Settings, hooks: EventHooks) -> None:
    """Wire tools, middleware, MCP, and the agent, then hand off to the session loop."""

    settings.agent_files_root.mkdir(parents=True, exist_ok=True)

    client = build_chat_client(settings)
    function_tools = [
        *load_function_tools(settings),
        *load_email_tools(settings),
        get_weather,
        get_system_status,
    ]
    middleware = list(get_agent_middleware(settings))

    async with AsyncExitStack() as stack:
        mcp_http_client: AsyncClient | None = None
        if settings.mcp_authorization_header:
            mcp_http_client = await stack.enter_async_context(
                AsyncClient(headers={"Authorization": settings.mcp_authorization_header}),
            )

        extra_tools: list = []
        if settings.mcp_server_url:
            mcp_tool = await stack.enter_async_context(
                MCPStreamableHTTPTool(
                    name=settings.mcp_server_label,
                    url=settings.mcp_server_url,
                    approval_mode="never_require",
                    http_client=mcp_http_client,
                ),
            )
            extra_tools.append(mcp_tool)

        mcp_direct: MCPClient | None = None
        mcp_remote_tool_names: list[str] = []
        if settings.mcp_server_url:
            mcp_direct = MCPClient(settings)
            await stack.enter_async_context(mcp_direct)
            try:
                remote_tools = await mcp_direct.list_tools()
                mcp_remote_tool_names = [t.name for t in remote_tools]
            except Exception as exc:
                logging.getLogger(__name__).warning(
                    "Direct MCP client could not list tools (LLM MCP tool may still work): %s",
                    exc,
                )

        all_tools = [*function_tools, *extra_tools]
        tool_labels = list_tool_labels(all_tools)

        log = logging.getLogger(__name__)
        banner = render_startup_banner(
            agent_name=AGENT_DISPLAY_NAME,
            tool_labels=tool_labels,
            middleware_labels=list(MIDDLEWARE_CHAIN_LABELS),
            workspace=str(settings.agent_files_root),
        )
        print(banner)
        if mcp_remote_tool_names:
            print(f"  MCP server tools (direct client): {', '.join(mcp_remote_tool_names)}")
        log_structured(
            log,
            logging.INFO,
            "application_ready",
            agent=AGENT_DISPLAY_NAME,
            tools=tool_labels,
            middleware=list(MIDDLEWARE_CHAIN_LABELS),
            workspace=str(settings.agent_files_root),
            mcp_enabled=bool(settings.mcp_server_url),
            mcp_remote_tools=mcp_remote_tool_names,
        )

        await emit(
            hooks.on_application_startup,
            StartupContext(
                tool_names=tuple(tool_labels),
                middleware_names=MIDDLEWARE_CHAIN_LABELS,
                workspace_root=str(settings.agent_files_root),
            ),
        )

        memory_store = create_memory_store()
        user_memory_provider = UserMemoryProvider()
        audit_store = AuditHistoryProvider()
        important_sender = ImportantSenderMemory(
            settings.agent_files_root / "important_senders.json",
        )
        context_providers = [
            memory_store,
            user_memory_provider,
            important_sender,
            audit_store,
        ]

        agent = Agent(
            client,
            name="StarterAgent",
            instructions=_agent_instructions(settings),
            tools=all_tools,
            middleware=middleware,
            context_providers=context_providers,
        )

        await stack.enter_async_context(agent)

        session_manager = SessionManager(agent)
        session_manager.create()
        setattr(agent, "session", session_manager)

        wrapped = AgentWithMCP(agent, mcp_direct)
        await _run_session(wrapped, settings, hooks)


async def _run_emails_workflow(settings: Settings) -> None:
    """Fetch mail and print an LLM summary (see :mod:`agent.workflows.email_summarization_workflow`)."""

    text = await run_email_summarization_workflow(settings)
    print(text)


def main() -> None:
    """CLI entry: ``ms-agent`` script or ``python -m agent.main``."""

    parser = argparse.ArgumentParser(description="Microsoft Agent Framework starter agent.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Load .env and configuration only, then exit successfully.",
    )
    parser.add_argument(
        "--emails",
        action="store_true",
        help="Run email fetch + summarization (requires EMAIL_PROVIDER and OAuth; see README).",
    )
    parser.add_argument(
        "--workflow",
        dest="workflow_input",
        nargs="?",
        const="hello world",
        default=None,
        metavar="TEXT",
        help='Run the Step 5 text workflow (default text: "hello world") and exit; no LLM required.',
    )
    args = parser.parse_args()

    load_dotenv()

    settings = load_settings()
    _configure_logging(settings.log_level)

    log = logging.getLogger(__name__)
    log.info("Configuration: %s", describe_config_status(settings))

    if args.check:
        print("Configuration OK:", describe_config_status(settings))
        return

    if args.emails:
        try:
            asyncio.run(_run_emails_workflow(settings))
        except Exception as exc:
            log_exception(log, exc, phase="email_summarization", mode="cli")
            print("Email workflow error; see logs.")
            sys.exit(1)
        return

    if args.workflow_input is not None:
        try:
            asyncio.run(run_workflow_and_print(args.workflow_input))
        except Exception as exc:
            log_exception(log, exc, phase="workflow.run", mode="cli")
            print("Workflow error; see logs.")
            sys.exit(1)
        return

    hooks = default_event_hooks()
    try:
        asyncio.run(_async_main(settings, hooks))
    except KeyboardInterrupt:
        with suppress(BaseException):
            print("\nInterrupted.")


if __name__ == "__main__":
    main()
