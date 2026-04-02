"""Sandboxed file read/write tools confined to a single workspace directory.

All paths are *relative* to the configured root (see ``AGENT_FILES_ROOT`` / :class:`agent.config.Settings`).
This blocks ``..`` and absolute paths that would escape the workspace.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Annotated

from agent_framework import tool
from pydantic import Field

_LOG = logging.getLogger(__name__)

# Tunable limits to avoid huge reads/writes through the model.
_DEFAULT_MAX_READ_BYTES = 256_000
_DEFAULT_MAX_WRITE_BYTES = 512_000


class SafePathError(ValueError):
    """Raised when a requested path leaves the allowed workspace."""


def resolve_safe_path(user_path: str, root: Path) -> Path:
    """Return ``root / user_path`` as a resolved path that must stay under ``root``.

    Raises:
        SafePathError: If the path is absolute, empty, or resolves outside ``root``.
    """

    text = (user_path or "").strip()
    if not text:
        raise SafePathError("Path must be non-empty.")
    if Path(text).is_absolute():
        raise SafePathError("Absolute paths are not allowed; use a path relative to the workspace.")

    root_resolved = root.resolve()
    candidate = (root_resolved / text).resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise SafePathError("Path escapes the workspace (invalid use of '..').") from exc
    return candidate


def build_file_tools(
    allowed_root: Path,
    *,
    max_read_bytes: int = _DEFAULT_MAX_READ_BYTES,
    max_write_bytes: int = _DEFAULT_MAX_WRITE_BYTES,
) -> tuple:
    """Create read/write tools bound to ``allowed_root``.

    Returns:
        Tuple of :class:`FunctionTool` instances to spread into the agent tool list.

    Args:
        allowed_root: Directory that contains all readable/writable files.
        max_read_bytes: Cap for :func:`read_agent_file`.
        max_write_bytes: Cap for :func:`write_agent_file` (UTF-8 encoded size).
    """

    root = allowed_root.resolve()

    @tool(
        name="read_agent_file",
        approval_mode="never_require",
        description=(
            "Read a UTF-8 text file inside the agent workspace. "
            "Path is relative to the workspace root (no absolute paths, no '..')."
        ),
    )
    def read_agent_file(
        relative_path: Annotated[
            str,
            Field(description="File path relative to the workspace, e.g. notes/hello.txt"),
        ],
    ) -> str:
        try:
            path = resolve_safe_path(relative_path, root)
        except SafePathError as exc:
            return f"Error: {exc}"
        if not path.is_file():
            return f"Error: not a file: {relative_path!r}"
        size = path.stat().st_size
        if size > max_read_bytes:
            return f"Error: file too large ({size} bytes; max {max_read_bytes})."
        try:
            return path.read_text(encoding="utf-8")
        except OSError as exc:
            _LOG.exception("read_agent_file failed")
            return f"Error: could not read file: {exc}"

    @tool(
        name="write_agent_file",
        approval_mode="never_require",
        description=(
            "Create or overwrite a UTF-8 text file in the agent workspace. "
            "Parent directories are created as needed. Path must be relative to the workspace."
        ),
    )
    def write_agent_file(
        relative_path: Annotated[str, Field(description="Destination path under the workspace.")],
        content: Annotated[str, Field(description="Full text to write.")],
    ) -> str:
        encoded = content.encode("utf-8")
        if len(encoded) > max_write_bytes:
            return f"Error: content too large ({len(encoded)} bytes; max {max_write_bytes})."
        try:
            path = resolve_safe_path(relative_path, root)
        except SafePathError as exc:
            return f"Error: {exc}"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        except OSError as exc:
            _LOG.exception("write_agent_file failed")
            return f"Error: could not write file: {exc}"
        return f"Wrote {len(encoded)} bytes to {relative_path!r}."

    return (read_agent_file, write_agent_file)
