"""Azure Functions hosting (Step 6) — import smoke test and optional E2E.

End-to-end test (requires Azure Functions Core Tools, Azurite or storage, Ollama with the
configured model pulled)::

    set RUN_AZURE_HOSTING_E2E=1
    pytest tests/test_hosting.py -m integration -s
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from ollama_util import ollama_model_available, ollama_server_reachable

_ROOT = Path(__file__).resolve().parents[1]
_HOST_DIR = _ROOT / "src" / "host"
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))


def test_hosting_files_exist() -> None:
    assert (_HOST_DIR / "function_app.py").is_file()
    assert (_HOST_DIR / "host.json").is_file()
    assert (_HOST_DIR / "local.settings.sample.json").is_file()


def test_function_app_imports_and_registers_agent() -> None:
    """Module should import and register the Ollama-backed agent."""

    pytest.importorskip("agent_framework_azurefunctions", reason="pip install -e '.[hosting]' --pre")
    import host.function_app as fa

    assert fa.app is not None
    assert fa.HOST_AGENT_NAME
    assert fa.HOST_AGENT_NAME in fa.app.agents


@pytest.mark.integration
def test_azure_functions_host_ollama_smoke_e2e() -> None:
    if not os.environ.get("RUN_AZURE_HOSTING_E2E"):
        pytest.skip("Set RUN_AZURE_HOSTING_E2E=1 to run (needs func, storage, Ollama + pulled model).")
    if not shutil.which("func"):
        pytest.skip("Azure Functions Core Tools (func) not on PATH.")

    ollama_host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").strip()
    ollama_model = os.environ.get("OLLAMA_MODEL", "llama3.1").strip()
    if not ollama_server_reachable(ollama_host):
        pytest.skip(f"Ollama not reachable at {ollama_host}")
    if not ollama_model_available(ollama_host, ollama_model):
        pytest.skip(f"Model {ollama_model!r} not pulled; run: ollama pull {ollama_model}")

    agent_name = os.environ.get("HOST_AGENT_NAME", "StarterAgent")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(_SRC)
    env.setdefault("AzureWebJobsStorage", "UseDevelopmentStorage=true")
    env.setdefault("FUNCTIONS_WORKER_RUNTIME", "python")
    env.setdefault("AzureWebJobsFeatureFlags", "EnableWorkerIndexing")
    env.setdefault("OLLAMA_HOST", ollama_host)
    env.setdefault("OLLAMA_MODEL", ollama_model)

    proc = subprocess.Popen(
        ["func", "start", "--port", "7071"],
        cwd=str(_HOST_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        url_health = "http://localhost:7071/api/health"
        url_run = f"http://localhost:7071/api/agents/{agent_name}/run"
        body = "Hello from Ollama agent!"
        deadline = time.time() + 120
        last_err: str | None = None
        while time.time() < deadline:
            try:
                r = httpx.get(url_health, timeout=2.0)
                if r.status_code == 200:
                    break
            except httpx.HTTPError as exc:
                last_err = str(exc)
            time.sleep(1.0)
        else:
            pytest.fail(f"Host did not become healthy: {last_err}")

        resp = httpx.post(
            url_run,
            content=body,
            headers={"Content-Type": "text/plain"},
            timeout=120.0,
        )
        print("Status:", resp.status_code)
        print("Body:", resp.text[:2000])
        assert resp.status_code == 200, resp.text
        text = (resp.text or "").strip()
        assert len(text) > 10, f"unexpected empty or trivial body: {text!r}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    agent_name = os.environ.get("HOST_AGENT_NAME", "StarterAgent")
    url = f"http://localhost:7071/api/agents/{agent_name}/run"
    msg = "Hello from Ollama agent!"
    r = httpx.post(url, content=msg, headers={"Content-Type": "text/plain"}, timeout=120.0)
    print(r.status_code, r.text)
