"""Multi-turn conversation helper using Microsoft Agent Framework :class:`AgentSession`.

Matches the Step 3 pattern: ``session = agent.create_session()`` then
``await agent.run(..., session=session)`` so context persists across turns.
"""

from __future__ import annotations

import logging
from agent_framework import Agent, AgentResponse, AgentSession

from agent.handlers.event_handler import log_structured

_LOG = logging.getLogger(__name__)


class SessionManager:
    """Wraps :class:`agent_framework.AgentSession` for a single conversational thread."""

    def __init__(self, agent: Agent) -> None:
        self._agent = agent
        self._session: AgentSession | None = None

    @property
    def session(self) -> AgentSession | None:
        """The underlying :class:`AgentSession` (``None`` until :meth:`create`)."""

        return self._session

    def create(self) -> None:
        """Start a new session; conversation history begins empty."""

        self._session = self._agent.create_session()

    def reset(self) -> None:
        """Discard the current thread and open a fresh session (same as :meth:`create`)."""

        self.create()

    async def run(self, message: str) -> AgentResponse:
        """Run one user turn with stored session context."""

        if self._session is None:
            raise RuntimeError("No active session: call create() or reset() first.")

        response = await self._agent.run(message, session=self._session)
        text = (response.text or "").strip()
        session_id = getattr(self._session, "session_id", None)

        log_structured(
            _LOG,
            logging.INFO,
            "multi_turn_turn",
            user_message=message,
            agent_response=text,
            session_id=session_id,
        )
        return response
