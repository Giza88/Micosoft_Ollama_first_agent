"""Startup banner and structured log helpers."""

from __future__ import annotations

from agent.handlers.event_handler import render_startup_banner


def test_render_startup_banner_includes_sections() -> None:
    text = render_startup_banner(
        agent_name="TestAgent",
        tool_labels=("a", "b"),
        middleware_labels=("mw1",),
        workspace="/tmp/ws",
    )
    assert "TestAgent" in text
    assert "a, b" in text
    assert "mw1" in text
    assert "/tmp/ws" in text
