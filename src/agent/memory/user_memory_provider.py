"""User name in session state + injected personalization (Microsoft Learn Step 4 pattern)."""

from __future__ import annotations

import logging
from typing import Any

from agent.handlers.event_handler import log_structured
from agent_framework import (
    AgentSession,
    BaseContextProvider,
    Message,
    SessionContext,
)

# Microsoft Learn uses the name ``ContextProvider``; the SDK exports ``BaseContextProvider``.
ContextProvider = BaseContextProvider

_LOG = logging.getLogger(__name__)


def _message_text(message: Message) -> str:
    return (message.text or "").strip()


def _extract_name_from_user_text(text: str) -> str | None:
    lower = text.lower()
    key = "my name is"
    idx = lower.find(key)
    if idx < 0:
        return None
    tail = text[idx + len(key) :].strip()
    tail = tail.strip().strip("\"'")
    tail = tail.rstrip(".!?")
    return tail or None


class UserMemoryProvider(ContextProvider):
    """Stores ``user_name`` in provider session state and injects brief instructions each turn."""

    DEFAULT_SOURCE_ID = "user_memory"

    def __init__(self) -> None:
        super().__init__(self.DEFAULT_SOURCE_ID)

    async def before_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        user_name = state.get("user_name")
        if user_name:
            instruction = (
                f"The user's name is {user_name}. Always address them by name."
            )
        else:
            instruction = (
                "You don't know the user's name yet. Ask for it politely."
            )

        context.extend_instructions(self.source_id, instruction)

        log_structured(
            _LOG,
            logging.INFO,
            "user_memory_before_run",
            session_id=session.session_id,
            user_name_present=bool(user_name),
            injected_instruction=instruction,
        )

    async def after_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        prior = state.get("user_name")
        extracted: str | None = None
        for message in context.input_messages:
            if message.role != "user":
                continue
            text = _message_text(message)
            name = _extract_name_from_user_text(text)
            if name:
                extracted = name
                break

        log_structured(
            _LOG,
            logging.INFO,
            "user_memory_after_run",
            session_id=session.session_id,
            prior_user_name=prior,
            extracted_name=extracted,
        )

        if extracted and extracted != prior:
            state["user_name"] = extracted
            log_structured(
                _LOG,
                logging.INFO,
                "user_memory_state_change",
                session_id=session.session_id,
                user_name=extracted,
                previous_user_name=prior,
            )
