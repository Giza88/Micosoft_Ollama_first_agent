"""Local chat history and audit storage using :class:`InMemoryHistoryProvider`."""

from __future__ import annotations

from agent_framework import InMemoryHistoryProvider


def create_memory_store() -> InMemoryHistoryProvider:
    """Primary in-session history: load prior turns and persist new ones."""

    return InMemoryHistoryProvider(load_messages=True)


class AuditHistoryProvider(InMemoryHistoryProvider):
    """Append-only audit trail of inputs, outputs, and context from other providers."""

    def __init__(self) -> None:
        super().__init__(
            source_id="audit",
            load_messages=False,
            store_context_messages=True,
        )
