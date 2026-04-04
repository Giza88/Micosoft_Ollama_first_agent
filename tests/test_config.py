"""Lightweight tests for configuration helpers."""

from __future__ import annotations

import os

import pytest

from agent.config import describe_config_status, load_settings


def test_load_settings_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    monkeypatch.delenv("MCP_SERVER_URL", raising=False)
    monkeypatch.delenv("AGENT_FILES_ROOT", raising=False)
    monkeypatch.chdir(tmp_path)
    s = load_settings()
    assert s.llm_provider == "ollama"
    assert s.ollama_model == "llama3.1"
    assert s.ollama_host == "http://localhost:11434"
    assert s.mcp_server_url is None
    assert s.agent_files_root == (tmp_path / "agent_data").resolve()


def test_describe_config_status_summary(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OLLAMA_MODEL", "mistral")
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    monkeypatch.delenv("MCP_SERVER_URL", raising=False)
    monkeypatch.delenv("AGENT_FILES_ROOT", raising=False)
    text = describe_config_status(load_settings())
    assert "mistral" in text
    assert "ollama_host" in text
