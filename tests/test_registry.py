"""Tool registry helpers."""

from __future__ import annotations

from agent.tools.builtin import get_utc_time
from agent.tools.registry import list_tool_labels, tool_display_name


def test_tool_display_name_uses_function_tool_name() -> None:
    assert tool_display_name(get_utc_time) == "get_utc_time"


def test_list_tool_labels_order() -> None:
    labels = list_tool_labels([get_utc_time])
    assert labels == ["get_utc_time"]
