"""Optional lifecycle hooks for the application (not the same as Agent Framework middleware).

Use :class:`EventHooks` to plug in telemetry, feature flags, or custom banners without
tangling ``main.py``. Hooks may be sync or async; :func:`emit` awaits when needed.
"""

from __future__ import annotations

import inspect
import json
import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any

_LOG = logging.getLogger(__name__)


@dataclass
class StartupContext:
    """Payload for ``on_application_startup``."""

    tool_names: tuple[str, ...]
    middleware_names: tuple[str, ...]
    workspace_root: str


@dataclass
class EventHooks:
    """Replace defaults in tests or from a future DI container.

    Each hook is optional. Return ``None`` or a coroutine; both are supported.
    """

    on_application_startup: Callable[[StartupContext], Awaitable[None] | None] | None = None
    on_user_turn_start: Callable[[str], Awaitable[None] | None] | None = None
    # (user_text, assistant_text_preview)
    on_user_turn_end: Callable[[str, str], Awaitable[None] | None] | None = None


async def emit(
    hook: Callable[..., Awaitable[Any] | Any] | None,
    *args: Any,
    **kwargs: Any,
) -> None:
    """Invoke ``hook`` if set; ``await`` the result when it is awaitable."""

    if hook is None:
        return
    try:
        result = hook(*args, **kwargs)
        if inspect.isawaitable(result):
            await result
    except Exception:
        _LOG.exception("event=hooks.failure hook=%s", getattr(hook, "__name__", repr(hook)))
        raise


def default_event_hooks() -> EventHooks:
    """Default no-op hooks; swap for custom behavior in ``main`` or tests."""

    return EventHooks()


def render_startup_banner(
    *,
    agent_name: str,
    tool_labels: Sequence[str],
    middleware_labels: Sequence[str],
    workspace: str,
) -> str:
    """Build a multi-line ASCII banner (print to stdout or log as a single block)."""

    tools_line = ", ".join(tool_labels) if tool_labels else "(none)"
    mw_line = ", ".join(middleware_labels) if middleware_labels else "(none)"
    lines = [
        "=" * 62,
        f"  {agent_name}",
        f"  Workspace: {workspace}",
        f"  Tools ({len(tool_labels)}): {tools_line}",
        f"  Middleware ({len(middleware_labels)}): {mw_line}",
        "=" * 62,
    ]
    return "\n".join(lines)


def log_structured(logger: logging.Logger, level: int, event: str, **fields: Any) -> None:
    """Emit one JSON object per line for easy grep and log aggregation."""

    payload = {"event": event, **fields}
    logger.log(level, "%s", json.dumps(payload, sort_keys=True, default=str))
