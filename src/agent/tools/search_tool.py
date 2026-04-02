"""Dummy search tool — swap the body for a real retriever, web search, or vector DB later."""

from __future__ import annotations

from typing import Annotated

from agent_framework import tool
from pydantic import Field


@tool(
    name="dummy_search",
    approval_mode="never_require",
    description="Placeholder search. Returns canned 'hits' so the agent can demonstrate tool use.",
)
def dummy_search(
    query: Annotated[str, Field(description="Search query from the user or the model.")],
    max_results: Annotated[
        int,
        Field(description="Maximum number of fake results to return.", ge=1, le=10),
    ] = 3,
) -> str:
    """Simulate a search API without network calls.

    Replace this implementation with httpx calls, Azure AI Search, etc., while keeping
    the same tool name or updating agent instructions accordingly.
    """

    hits = [
        f"(demo) Overview of {query!r} — topic summary placeholder.",
        f"(demo) Related concepts to {query!r} — see your knowledge base.",
        f"(demo) FAQ entry mentioning {query!r} — replace with real snippets.",
    ][:max_results]
    lines = [f"{i + 1}. {h}" for i, h in enumerate(hits)]
    return "Dummy search results (not live data):\n" + "\n".join(lines)
