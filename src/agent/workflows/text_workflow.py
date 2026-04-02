"""Step 5 sample workflow: uppercase then reverse (Microsoft Learn pattern)."""

from __future__ import annotations

import logging
from agent.handlers.event_handler import log_structured
from agent_framework import Executor, Workflow, WorkflowBuilder, WorkflowContext, executor, handler
from typing_extensions import Never

_LOG = logging.getLogger(__name__)


class UpperCase(Executor):
    """Uppercases incoming text and forwards to the next executor."""

    def __init__(self, id: str) -> None:
        super().__init__(id=id)

    @handler
    async def to_upper_case(self, text: str, ctx: WorkflowContext[str]) -> None:
        log_structured(
            _LOG,
            logging.INFO,
            "workflow_executor_start",
            executor_id=self.id,
            handler="to_upper_case",
            input_preview=text[:500],
        )
        upper = text.upper()
        log_structured(
            _LOG,
            logging.INFO,
            "workflow_message_sent",
            from_executor=self.id,
            message_to_downstream=upper,
        )
        await ctx.send_message(upper)
        log_structured(
            _LOG,
            logging.INFO,
            "workflow_executor_end",
            executor_id=self.id,
            handler="to_upper_case",
        )


@executor(id="reverse_text")
async def reverse_text(text: str, ctx: WorkflowContext[Never, str]) -> None:
    log_structured(
        _LOG,
        logging.INFO,
        "workflow_executor_start",
        executor_id="reverse_text",
        handler="reverse_text",
        input_preview=text[:500],
    )
    out = text[::-1]
    log_structured(
        _LOG,
        logging.INFO,
        "workflow_output_yielded",
        executor_id="reverse_text",
        output=out,
    )
    await ctx.yield_output(out)
    log_structured(
        _LOG,
        logging.INFO,
        "workflow_executor_end",
        executor_id="reverse_text",
        handler="reverse_text",
    )


def create_workflow() -> Workflow:
    """Build the uppercase → reverse pipeline."""

    upper = UpperCase(id="upper_case")
    return WorkflowBuilder(start_executor=upper).add_edge(upper, reverse_text).build()
