"""Live reply text for the streaming chat endpoint.

With `stream=True` the CrewAI LLM emits an LLMStreamChunkEvent on CrewAI's global event bus for every
piece of text it receives from OpenAI. The bus is shared by all requests, so each event is matched to
its request by the agent that made the call: agents are built fresh for every message, so their ids
are unique. Stream chunk events are delivered synchronously and in order.

Only text chunks are forwarded; tool-call chunks (handoffs, tool arguments) are skipped. Text an agent
writes before calling a tool is possible, so the UI treats streamed text as a draft: a new step (agent
turn, tool call) clears it, and the final response replaces it.
"""

import threading
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from typing import Any

from crewai.events import LLMStreamChunkEvent, crewai_event_bus

TextSink = Callable[[str], None]

_sinks: dict[str, TextSink] = {}  # agent id -> where its text goes
_lock = threading.Lock()
_registered = False


def _on_chunk(_source: Any, event: LLMStreamChunkEvent) -> None:
    if event.tool_call or not event.chunk:
        return
    with _lock:
        sink = _sinks.get(event.agent_id or "")
    if sink:
        sink(event.chunk)


def _ensure_handler() -> None:
    global _registered
    with _lock:
        if _registered:
            return
        crewai_event_bus.on(LLMStreamChunkEvent)(_on_chunk)
        _registered = True


@contextmanager
def follow(agent_ids: Iterable[str], sink: TextSink) -> Iterator[None]:
    """While the block runs, send the text these agents' LLM calls stream to `sink`."""
    _ensure_handler()
    ids = [str(i) for i in agent_ids]
    with _lock:
        for i in ids:
            _sinks[i] = sink
    try:
        yield
    finally:
        with _lock:
            for i in ids:
                _sinks.pop(i, None)
