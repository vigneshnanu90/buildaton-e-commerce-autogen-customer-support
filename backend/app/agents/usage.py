"""Token usage per message.

The LLM client is built once and shared by every request (get_llm() is cached), so its own counters
add up all requests' tokens: reading them before and after a message also counts any other message
that was running at the same time. Instead, every usage report the client records is also added to
the run log of the message that made the call, found through a context variable. Context variables
follow the work into CrewAI's tasks and worker threads, so concurrent messages never mix.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from crewai.llms.base_llm import BaseLLM
from crewai.types.usage_metrics import UsageMetrics

from .crew.runlog import RunLog

_CURRENT: ContextVar[RunLog | None] = ContextVar("usage_log", default=None)
_installed = False


def _install() -> None:
    """Wrap BaseLLM._track_token_usage_internal (every provider records usage through it) once."""
    global _installed
    if _installed:
        return
    original = BaseLLM._track_token_usage_internal

    def track(self: BaseLLM, usage_data: dict[str, Any]) -> None:
        original(self, usage_data)
        log = _CURRENT.get()
        metrics = UsageMetrics.from_provider_dict(usage_data) if log is not None else None
        if log is not None and metrics is not None:
            log.add_usage(metrics)

    BaseLLM._track_token_usage_internal = track  # type: ignore[method-assign]
    _installed = True


@contextmanager
def count_into(log: RunLog) -> Iterator[None]:
    """LLM calls made inside this block (by this request) add their tokens to `log.usage`."""
    _install()
    log.usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "llm_calls": 0}
    token = _CURRENT.set(log)
    try:
        yield
    finally:
        _CURRENT.reset(token)
