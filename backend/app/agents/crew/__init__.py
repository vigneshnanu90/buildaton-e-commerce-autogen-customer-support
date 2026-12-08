"""The CrewAI crew: three agents run by a CrewAI Flow.

    Managing Agent ──┬─► Order Agent   (orders .xlsx · cart append)
                     └─► Support Agent (FAQ documents · Gmail escalation)

The Managing Agent works on every message first and either answers small talk itself or hands the
conversation off by calling a `transfer_to_<agent>` tool. Transfer tools are CrewAI tools with
`result_as_answer=True`, so the call ends that agent's turn at once. The SupportFlow router then
starts the agent the conversation was handed to, which uses its tools and writes the reply. A
specialist can hand off to the other one if the request turns out to belong there. The run ends at
the first text reply from any agent.

Each agent turn is a CrewAI Crew with one Task. Every tool call is written to a RunLog, which the
runner turns into the UI's cards and "Behind the reply" trace.

    prompts.py  agent instructions and handoff descriptions
    runlog.py   Step / RunLog
    agents.py   building the agents and their logged / transfer tools
    flow.py     SupportFlow (the routing between agents)
"""

import os

from app.config import get_settings  # noqa: F401  (also loads backend/.env into os.environ)

# No anonymous telemetry or trace upload from CrewAI (set before crewai is imported). The env / .env can override.
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("CREWAI_TRACING_ENABLED", "false")

from .agents import AGENTS, build_agents  # noqa: E402
from .flow import SupportFlow, SupportState  # noqa: E402
from .prompts import AGENT_LABEL, MANAGING, ORDER, SUPPORT  # noqa: E402
from .runlog import RunLog, Step, step_dict  # noqa: E402

__all__ = ["AGENTS", "AGENT_LABEL", "MANAGING", "ORDER", "SUPPORT", "RunLog", "Step", "SupportFlow",
           "SupportState", "build_agents", "step_dict"]
