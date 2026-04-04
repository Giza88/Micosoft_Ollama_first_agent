"""Typed configuration loaded from environment variables.

Environment variables are populated from the process environment. Call
``load_dotenv()`` from ``python-dotenv`` in ``main`` before ``load_settings()``
so a local ``.env`` file is applied.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _strip_or_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


@dataclass(frozen=True)
class Settings:
    """Immutable view of supported environment-driven settings."""

    llm_provider: str
    ollama_model: str
    ollama_host: str
    openai_api_key: str | None
    openai_model_id: str
    log_level: str
    mcp_server_url: str | None
    mcp_server_label: str
    mcp_authorization_header: str | None
    mcp_api_key: str | None
    mcp_max_reconnect_attempts: int
    mcp_reconnect_delay_seconds: float
    firestore_project_id: str | None
    agent_startup_prompt: str | None
    agent_files_root: Path
    email_provider: str
    gmail_client_secrets_path: Path
    gmail_token_path: Path
    outlook_client_id: str | None
    outlook_token_cache_path: Path
    email_summarization_count: int


def _load_files_root() -> Path:
    """Directory for :mod:`agent.tools.file_tool` (created on startup in ``main``)."""

    raw = _strip_or_none(os.getenv("AGENT_FILES_ROOT"))
    if raw:
        return Path(raw).expanduser().resolve()
    return (Path.cwd() / "agent_data").resolve()


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


def _path_env(name: str, default_relative_to_root: Path, files_root: Path) -> Path:
    raw = _strip_or_none(os.getenv(name))
    if raw:
        return Path(raw).expanduser().resolve()
    return (files_root / default_relative_to_root).resolve()


def load_settings() -> Settings:
    """Read configuration from the environment (including values from ``.env`` if loaded)."""

    files_root = _load_files_root()
    return Settings(
        llm_provider=os.getenv("LLM_PROVIDER", "ollama").strip().lower(),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.1").strip(),
        ollama_host=os.getenv("OLLAMA_HOST", "http://localhost:11434").strip(),
        openai_api_key=_strip_or_none(os.getenv("OPENAI_API_KEY")),
        openai_model_id=os.getenv("OPENAI_MODEL_ID", "gpt-4o-mini").strip(),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
        mcp_server_url=_strip_or_none(os.getenv("MCP_SERVER_URL")),
        mcp_server_label=os.getenv("MCP_SERVER_LABEL", "remote_mcp").strip(),
        mcp_authorization_header=_strip_or_none(os.getenv("MCP_AUTHORIZATION_HEADER")),
        mcp_api_key=_strip_or_none(os.getenv("MCP_API_KEY")),
        mcp_max_reconnect_attempts=_int_env("MCP_MAX_RECONNECT_ATTEMPTS", 2),
        mcp_reconnect_delay_seconds=_float_env("MCP_RECONNECT_DELAY_SECONDS", 1.0),
        firestore_project_id=_strip_or_none(os.getenv("FIRESTORE_PROJECT_ID")),
        agent_startup_prompt=_strip_or_none(os.getenv("AGENT_STARTUP_PROMPT")),
        agent_files_root=files_root,
        email_provider=os.getenv("EMAIL_PROVIDER", "none").strip().lower(),
        gmail_client_secrets_path=_path_env(
            "GMAIL_CLIENT_SECRETS_PATH",
            Path("credentials") / "gmail_client_secrets.json",
            files_root,
        ),
        gmail_token_path=_path_env("GMAIL_TOKEN_PATH", Path("credentials") / "gmail_token.json", files_root),
        outlook_client_id=_strip_or_none(os.getenv("OUTLOOK_CLIENT_ID")),
        outlook_token_cache_path=_path_env(
            "OUTLOOK_TOKEN_CACHE_PATH",
            Path("credentials") / "outlook_msal_cache.bin",
            files_root,
        ),
        email_summarization_count=_int_env("EMAIL_SUMMARIZATION_COUNT", 10),
    )


def describe_config_status(settings: Settings) -> str:
    """Human-readable summary for ``--check`` and startup logs (no secrets)."""

    mcp_ok = bool(settings.mcp_server_url)
    mcp_auth = bool(settings.mcp_authorization_header or settings.mcp_api_key)
    fs_ok = bool(settings.firestore_project_id)
    oa_ok = bool(settings.openai_api_key)
    parts = [
        f"llm_provider={settings.llm_provider!r}",
        f"ollama_model={settings.ollama_model!r}",
        f"ollama_host={settings.ollama_host!r}",
        f"openai_api_key={'set' if oa_ok else 'missing'}",
        f"openai_model_id={settings.openai_model_id!r}",
        f"email_provider={settings.email_provider!r}",
        f"mcp={'enabled' if mcp_ok else 'disabled'}",
        f"mcp_auth={'set' if mcp_auth else 'missing'}",
        f"firestore_project_id={'set' if fs_ok else 'unset'}",
        f"agent_files_root={settings.agent_files_root!s}",
    ]
    return ", ".join(parts)
