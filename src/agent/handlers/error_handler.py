"""Centralized logging for failures in the tool (function) pipeline and session loop.

Use :func:`log_exception` from ``except`` blocks in ``main`` or services.
Use :data:`tool_error_boundary_middleware` on the agent to capture tool exceptions
with consistent context.
"""

from __future__ import annotations

import logging
import traceback
from typing import Any

from agent_framework import FunctionInvocationContext, function_middleware

_LOG = logging.getLogger(__name__)


def log_exception(
    logger: logging.Logger,
    exc: BaseException,
    *,
    phase: str,
    **context: Any,
) -> None:
    """Log an exception with a stable ``event=`` prefix and optional key=value context.

    Args:
        logger: Typically ``logging.getLogger(__name__)`` or a component logger.
        exc: The caught exception.
        phase: Short label, e.g. ``session``, ``agent.run``, ``tool.invoke``.
        **context: Extra fields merged into the log message (stringified).
    """

    ctx = " ".join(f"{k}={v!r}" for k, v in context.items())
    suffix = f" {ctx}" if ctx else ""
    logger.error(
        "event=error phase=%s type=%s msg=%r%s",
        phase,
        type(exc).__name__,
        str(exc),
        suffix,
        exc_info=exc,
    )


def log_tool_failure(
    logger: logging.Logger,
    tool_name: str,
    exc: BaseException,
    *,
    arguments: Any = None,
) -> None:
    """Convenience wrapper for tool invocation errors."""

    log_exception(
        logger,
        exc,
        phase="tool.invoke",
        tool_name=tool_name,
        arguments=repr(arguments)[:500],
    )


@function_middleware
async def tool_error_boundary_middleware(context: FunctionInvocationContext, call_next) -> None:
    """Catch and log exceptions from tool execution, then re-raise for the framework."""

    name = getattr(context.function, "name", "unknown_tool")
    try:
        await call_next()
    except Exception as exc:
        log_tool_failure(_LOG, name, exc, arguments=context.arguments)
        raise
    except BaseException as exc:
        # KeyboardInterrupt, SystemExit — log stack for diagnostics without assuming tool bug
        _LOG.critical(
            "event=error phase=tool.invoke tool=%s base_exception=%s traceback=%s",
            name,
            type(exc).__name__,
            "".join(traceback.format_exception(exc)),
        )
        raise
