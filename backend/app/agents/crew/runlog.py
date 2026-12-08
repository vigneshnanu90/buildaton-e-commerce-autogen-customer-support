"""The run log: what happened while the agents handled one message (turns, tool calls, handoffs,
the reply and token usage). The runner builds the UI cards from it; a listener can follow it live
(the streaming endpoint)."""

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Step:
    agent: str                  # managing_agent / order_agent / support_agent
    kind: str                   # "turn" (agent started), "tool", "handoff" or "reply"
    name: str = ""              # tool name, or the handoff target
    content: str = ""           # tool result or reply text
    is_error: bool = False      # the tool raised (CrewAI passes the error back to the model)



@dataclass
class RunLog:
    steps: list[Step] = field(default_factory=list)
    handoff: str | None = None  # set by a transfer tool during the current agent turn
    usage: dict[str, int] = field(default_factory=dict)  # LLM tokens and calls, summed over agent turns
    listener: Callable[[Step], None] | None = None  # called with every new step (live progress)

    def add_usage(self, metrics: Any) -> None:
        for key, name in (("prompt_tokens", "prompt_tokens"), ("completion_tokens", "completion_tokens"),
                          ("total_tokens", "total_tokens"), ("successful_requests", "llm_calls")):
            self.usage[name] = self.usage.get(name, 0) + int(getattr(metrics, key, 0) or 0)

    def add(self, *args: Any, **kwargs: Any) -> None:
        step = Step(*args, **kwargs)
        self.steps.append(step)
        if self.listener:
            self.listener(step)


def step_dict(step: Step) -> dict[str, Any]:
    return asdict(step)
