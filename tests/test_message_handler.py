"""Tests for message helper utilities."""

from __future__ import annotations

from agent_framework import Message

from agent.handlers.message_handler import latest_user_text


def test_latest_user_text_finds_last_user() -> None:
    messages = [
        Message("user", ["hello"]),
        Message("assistant", ["hi"]),
        Message("user", ["second"]),
    ]
    assert latest_user_text(messages) == "second"


def test_latest_user_text_none_when_no_user() -> None:
    messages = [Message("system", ["sys"]), Message("assistant", ["only"])]
    assert latest_user_text(messages) is None
