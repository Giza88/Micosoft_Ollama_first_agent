"""System status snapshot: OS, Python version, and host uptime (best-effort, stdlib only)."""

from __future__ import annotations

import platform
import re
import subprocess
import sys
import time
from typing import Final

from agent_framework import tool


def _uptime_seconds() -> float | None:
    """Return approximate seconds since boot, or None if unavailable."""

    if sys.platform.startswith("linux"):
        try:
            with open("/proc/uptime", encoding="utf-8") as f:
                return float(f.read().split()[0])
        except (OSError, ValueError, IndexError):
            return None

    if sys.platform == "win32":
        try:
            import ctypes

            ms = ctypes.windll.kernel32.GetTickCount64()
            return float(ms) / 1000.0
        except Exception:
            return None

    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(
                ["sysctl", "-n", "kern.boottime"],
                text=True,
                timeout=5,
            )
            m = re.search(r"sec\s*=\s*(\d+)", out)
            if m:
                boot = int(m.group(1))
                return max(0.0, time.time() - float(boot))
        except Exception:
            return None

    return None


def _format_duration(seconds: float) -> str:
    s = int(round(seconds))
    days, rem = divmod(s, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


_UPTIME_UNAVAILABLE: Final[str] = "uptime: unavailable on this platform"


@tool(approval_mode="never_require")
def get_system_status() -> str:
    """Return OS name, Python version, and system uptime where detectable."""

    os_line = f"OS: {platform.system()} {platform.release()} ({platform.machine()})"
    py_line = f"Python: {sys.version.split()[0]} ({sys.implementation.name})"
    up = _uptime_seconds()
    if up is None:
        up_line = _UPTIME_UNAVAILABLE
    else:
        up_line = f"Uptime (approx.): {_format_duration(up)} since boot"
    return f"{os_line}\n{py_line}\n{up_line}"
