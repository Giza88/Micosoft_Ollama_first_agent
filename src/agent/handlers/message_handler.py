"""User-message handling utilities and chat-layer middleware.

Chat middleware runs around each model call and can inspect or log the message list.
Keep side effects small and fast; offload heavy work to background tasks if needed.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from agent_framework import ChatContext, Message, chat_middleware

_LOG = logging.getLogger(__name__)


def latest_user_text(messages: Sequence[Message]) -> str | None:
    """Return text from the most recent user message, if any.

    Walks from the end of ``messages`` because the latest turn is usually last.
    """

    for msg in reversed(messages):
        if getattr(msg, "role", None) == "user":
            text = getattr(msg, "text", None) or ""
            stripped = text.strip()
            if stripped:
                return stripped
    return None


@chat_middleware
async def message_audit_middleware(context: ChatContext, call_next) -> None:
    """Structured logging for each chat/model round (user snippet + completion signal).

    This sits in the *chat* pipeline (not the tool pipeline). Pair with
    ``error_handler.tool_error_boundary_middleware`` for function-level errors.
    """

    user_preview = latest_user_text(context.messages)
    if user_preview is not None:
        _LOG.info(
            "event=chat.turn user_chars=%s preview=%r",
            len(user_preview),
            user_preview[:200],
        )
    else:
        _LOG.debug("event=chat.turn user_message=none")

    await call_next()

    has_result = context.result is not None
    _LOG.info("event=chat.complete has_result=%s stream=%s", has_result, context.stream)
