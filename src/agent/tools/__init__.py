"""Agent tools: register function tools and (optionally) MCP-backed tools in ``main``.

Pattern:
- One module per tool family (``search_tool``, ``file_tool``, …).
- :func:`load_function_tools` is the single registry used by ``main`` so tests can patch
  or call it with real :class:`agent.config.Settings`.
"""

from __future__ import annotations

from collections.abc import Sequence

from agent_framework import ToolTypes

from agent.config import Settings
from agent.tools.builtin import get_utc_time
from agent.tools.file_tool import build_file_tools
from agent.tools.search_tool import dummy_search
from agent.tools.system_info_tool import get_system_info


def load_function_tools(settings: Settings) -> Sequence[ToolTypes]:
    """Return all function tools (``@tool``) for the agent.

    Args:
        settings: Used for workspace-backed tools (see ``agent_files_root``).

    Steps when adding tools:
        1. Implement a module under ``tools/``.
        2. Import the tool(s) here.
        3. Append to the list returned below (order can affect model preference).
    """

    file_tools = build_file_tools(settings.agent_files_root)
    return [
        get_utc_time,
        dummy_search,
        get_system_info,
        *file_tools,
    ]
