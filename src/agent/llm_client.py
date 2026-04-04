"""Build the chat client from :class:`agent.config.Settings` (Ollama default; cloud via ``LLM_PROVIDER``)."""

from __future__ import annotations

from typing import Any

from agent.config import Settings


def build_chat_client(settings: Settings) -> Any:
    """Return an Agent Framework chat client.

    Switch models by setting ``LLM_PROVIDER`` in the environment:

    - ``ollama`` (default) — local :class:`agent_framework.ollama.OllamaChatClient`
    - ``openai`` — :class:`agent_framework.openai.OpenAIChatClient` (requires ``OPENAI_API_KEY``)

    Other providers can be added here as new branches.
    """

    provider = settings.llm_provider.lower().strip()
    if provider == "ollama":
        from agent_framework.ollama import OllamaChatClient

        return OllamaChatClient(
            host=settings.ollama_host,
            model_id=settings.ollama_model,
        )
    if provider == "openai":
        from agent_framework.openai import OpenAIChatClient

        if not settings.openai_api_key:
            raise OSError(
                "OPENAI_API_KEY is required when LLM_PROVIDER=openai. "
                "Set it in the environment or .env file.",
            )
        return OpenAIChatClient(
            model=settings.openai_model_id,
            api_key=settings.openai_api_key,
        )
    raise ValueError(
        f"Unsupported LLM_PROVIDER={settings.llm_provider!r}. Use 'ollama' or 'openai'.",
    )
