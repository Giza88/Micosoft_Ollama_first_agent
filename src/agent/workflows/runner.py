"""Run the demo text workflow and surface outputs / final state."""

from __future__ import annotations

import logging
from typing import Any

from agent.handlers.event_handler import log_structured
from agent.workflows.text_workflow import create_workflow
from agent_framework import WorkflowRunState

_LOG = logging.getLogger(__name__)


async def run_text_workflow(input_text: str) -> tuple[list[Any], WorkflowRunState]:
    """Execute :func:`create_workflow` with ``input_text``; return outputs and final run state."""

    log_structured(
        _LOG,
        logging.INFO,
        "workflow_run_start",
        input_text=input_text,
    )
    workflow = create_workflow()
    events = await workflow.run(input_text)
    outputs = events.get_outputs()
    final_state = events.get_final_state()
    log_structured(
        _LOG,
        logging.INFO,
        "workflow_run_complete",
        outputs=outputs,
        final_state=str(final_state),
    )
    return outputs, final_state


# Friendly alias matching Microsoft Learn / CLI naming.
run_workflow = run_text_workflow


async def run_workflow_and_print(input_text: str) -> None:
    """Run the workflow and print Learn-style lines (for CLI or quick demos)."""

    outputs, final_state = await run_text_workflow(input_text)
    print(f"Output: {outputs}")
    print(f"Final state: {final_state}")
