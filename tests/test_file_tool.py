"""Tests for sandbox path logic used by file tools."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent.tools.file_tool import SafePathError, resolve_safe_path


def test_resolve_safe_path_accepts_nested_file(tmp_path: Path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    target = root / "a" / "b.txt"
    target.parent.mkdir(parents=True)
    target.write_text("x", encoding="utf-8")
    resolved = resolve_safe_path("a/b.txt", root)
    assert resolved == target.resolve()


def test_resolve_safe_path_rejects_traversal(tmp_path: Path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    with pytest.raises(SafePathError):
        resolve_safe_path("../outside.txt", root)


def test_resolve_safe_path_rejects_absolute(tmp_path: Path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    with pytest.raises(SafePathError):
        resolve_safe_path(str(root / "x.txt"), root)
