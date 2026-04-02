"""Cross-cutting agent behavior: middleware (handlers) and optional lifecycle hooks.

Middleware is registered with :class:`agent_framework.Agent` and runs inside the framework.
Lifecycle hooks in :mod:`agent.handlers.event_handler` run from application code (e.g. ``main``).
"""

from __future__ import annotations

from collections.abc import Sequence

from agent_framework import MiddlewareTypes

from agent.config import Settings
from agent.handlers.error_handler import tool_error_boundary_middleware
from agent.handlers.event_handler import (
    EventHooks,
    StartupContext,
    default_event_hooks,
    emit,
    log_structured,
    render_startup_banner,
)
from agent.handlers.message_handler import message_audit_middleware

# Stable identifiers for banners, metrics, and tests (keep in sync with ``get_agent_middleware``).
MIDDLEWARE_CHAIN_LABELS: tuple[str, ...] = (
    "message_audit",
    "tool_error_boundary",
)


def get_agent_middleware(_settings: Settings) -> Sequence[MiddlewareTypes]:
    """Return middleware for ``Agent(..., middleware=...)`` in pipeline order.

    Order matters: message audit wraps chat calls; the tool boundary wraps each tool.
    Add agent-level middleware (``agent_middleware``) here when you need run-wide hooks.
    """

    return [
        message_audit_middleware,
        tool_error_boundary_middleware,
    ]


__all__ = [
    "EventHooks",
    "MIDDLEWARE_CHAIN_LABELS",
    "StartupContext",
    "default_event_hooks",
    "emit",
    "get_agent_middleware",
    "log_structured",
    "message_audit_middleware",
    "render_startup_banner",
    "tool_error_boundary_middleware",
]
