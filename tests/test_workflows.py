"""Step 5 workflow demo: uppercase → reverse.

Run as script::

    python tests/test_workflows.py

Or::

    python -m agent.main --workflow "hello world"
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_ROOT / "src"))

from agent.workflows.text_workflow import create_workflow
from agent_framework import WorkflowRunState


@pytest.mark.asyncio
async def test_create_workflow_upper_then_reverse() -> None:
    workflow = create_workflow()
    events = await workflow.run("hello world")
    assert events.get_outputs() == ["DLROW OLLEH"]
    assert events.get_final_state() == WorkflowRunState.IDLE


def test_script_main_prints() -> None:
    from agent.workflows.runner import run_text_workflow

    async def _inner() -> None:
        outputs, final_state = await run_text_workflow("hello world")
        print(f"Output: {outputs}")
        print(f"Final state: {final_state}")
        assert outputs == ["DLROW OLLEH"]
        assert "IDLE" in str(final_state)

    asyncio.run(_inner())


if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from agent.workflows.runner import run_workflow_and_print

    text = "hello world" if len(sys.argv) < 2 else " ".join(sys.argv[1:])
    asyncio.run(run_workflow_and_print(text))
