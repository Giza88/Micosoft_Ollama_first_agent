"""Helpers for introspecting the tool list (startup banner, metrics, tests)."""

from __future__ import annotations

from collections.abc import Sequence


def tool_display_name(item: object) -> str:
    """Stable label for a function tool or an MCP / remote tool object."""

    name = getattr(item, "name", None)
    if isinstance(name, str) and name.strip():
        return name.strip()
    return type(item).__name__


def list_tool_labels(tools: Sequence[object]) -> list[str]:
    """Ordered display names for a sequence of tools (function tools + MCP clients, etc.)."""

    return [tool_display_name(t) for t in tools]
