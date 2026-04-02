"""Expose basic runtime information to the model (OS, Python, process context)."""

from __future__ import annotations

import platform
import sys
from pathlib import Path

from agent_framework import tool


@tool(
    name="get_system_info",
    approval_mode="never_require",
    description="Return OS, Python version, and working directory for debugging or user questions.",
)
def get_system_info() -> str:
    """Return a short, human-readable snapshot of the current process environment."""

    return (
        f"OS: {platform.system()} {platform.release()} ({platform.machine()})\n"
        f"Python: {sys.version.split()[0]} ({sys.executable})\n"
        f"CWD: {Path.cwd()}\n"
        f"Platform string: {platform.platform()}"
    )
