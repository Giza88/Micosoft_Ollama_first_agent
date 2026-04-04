"""Track frequently seen email senders and inject priority hints into the agent context."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from agent.handlers.event_handler import log_structured
from agent_framework import AgentSession, BaseContextProvider, SessionContext

_LOG = logging.getLogger(__name__)

# Rough extraction of an email address from a From header.
_EMAIL_IN_ANGLE = re.compile(r"<([^>]+)>")


def _sender_key(raw: str) -> str:
    raw = (raw or "").strip()
    m = _EMAIL_IN_ANGLE.search(raw)
    if m:
        return m.group(1).strip().lower()
    if "@" in raw:
        return raw.lower()
    return raw.lower() or "unknown"


class ImportantSenderMemory(BaseContextProvider):
    """Persists interaction counts per sender and boosts them in summaries / instructions."""

    DEFAULT_SOURCE_ID = "important_senders"

    def __init__(self, storage_path: Path) -> None:
        super().__init__(self.DEFAULT_SOURCE_ID)
        self._storage_path = storage_path
        self._counts: dict[str, int] = {}
        self._load()

    def _load(self) -> None:
        if not self._storage_path.is_file():
            return
        try:
            data = json.loads(self._storage_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "counts" in data and isinstance(data["counts"], dict):
                self._counts = {str(k): int(v) for k, v in data["counts"].items()}
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            _LOG.warning("Could not load important sender memory: %s", exc)

    def _save(self) -> None:
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "counts": self._counts}
        self._storage_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def record_sender_interaction(self, sender_raw: str, weight: int = 1) -> None:
        """Increment score for a sender (e.g. one email seen in a batch)."""

        key = _sender_key(sender_raw)
        if not key:
            return
        self._counts[key] = self._counts.get(key, 0) + weight
        self._save()

    def record_batch(self, senders: list[str]) -> None:
        for s in senders:
            self.record_sender_interaction(s, weight=1)

    def get_weight(self, sender_raw: str) -> int:
        return self._counts.get(_sender_key(sender_raw), 0)

    def top_senders(self, limit: int = 12) -> list[tuple[str, int]]:
        ranked = sorted(self._counts.items(), key=lambda x: (-x[1], x[0]))
        return ranked[:limit]

    def sort_by_priority(self, emails: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Sort email dicts (with ``sender`` key) by stored importance, then timestamp."""

        def score(e: dict[str, Any]) -> tuple[int, str]:
            s = str(e.get("sender") or "")
            return (self.get_weight(s), str(e.get("timestamp") or ""))

        return sorted(emails, key=score, reverse=True)

    async def before_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        top = self.top_senders(8)
        if not top:
            return
        lines = ", ".join(f"{addr} (weight {n})" for addr, n in top)
        instruction = (
            "Email priority hint: the user often receives mail from these addresses — "
            f"give them slightly higher attention in summaries when relevant: {lines}."
        )
        context.extend_instructions(self.source_id, instruction)
        log_structured(
            _LOG,
            logging.INFO,
            "important_sender_memory_inject",
            top_preview=lines[:500],
        )

    async def after_run(
        self,
        *,
        agent: Any,
        session: AgentSession,
        context: SessionContext,
        state: dict[str, Any],
    ) -> None:
        # Optional: learn from user messages mentioning senders — skipped for minimal scope.
        del session, context, state, agent
