"""Helpers for integration tests that call a local Ollama server."""

from __future__ import annotations

import httpx


def ollama_server_reachable(host: str) -> bool:
    base = host.rstrip("/")
    try:
        r = httpx.get(f"{base}/api/tags", timeout=2.0)
        return r.status_code == 200
    except Exception:
        return False


def ollama_model_available(host: str, model: str) -> bool:
    """True if Ollama lists a model matching ``model`` (e.g. ``llama3`` matches ``llama3:latest``)."""

    base = host.rstrip("/")
    try:
        r = httpx.get(f"{base}/api/tags", timeout=2.0)
        if r.status_code != 200:
            return False
        data = r.json()
        names = [m.get("name", "") for m in data.get("models", [])]
    except Exception:
        return False
    return any(n == model or n.startswith(f"{model}:") for n in names)
