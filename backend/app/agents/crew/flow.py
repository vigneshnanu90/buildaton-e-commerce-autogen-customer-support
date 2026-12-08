"""The CrewAI Flow that runs one message: start -> Managing Agent -> router -> Order / Support Agent
-> router -> ... -> done."""

from typing import Any

from crewai import Agent, Crew, CrewOutput, Process, Task
from crewai.flow.flow import Flow, listen, or_, router, start
from crewai.llms.base_llm import BaseLLM
from pydantic import BaseModel, PrivateAttr

from app.config import get_settings

from .agents import _task_description, build_agents
from .prompts import AGENT_LABEL, MANAGING, ORDER, SUPPORT
from .runlog import RunLog


class SupportState(BaseModel):
    message: str = ""
    history: list[tuple[str, str]] = []   # earlier (role, text) turns of this conversation
    next_agent: str | None = None         # the agent that works next; None = finished
    previous_agent: str | None = None     # who handed the message over
    turns: int = 0
    reply: str | None = None
    speaker: str = MANAGING               # the agent that wrote the reply
    routed_to: str | None = None          # set by fast routing (app/agents/fast_route.py): skip the Managing LLM call


class SupportFlow(Flow[SupportState]):
    """start -> Managing Agent -> router -> Order / Support Agent -> router -> ... -> done."""

    _llm: BaseLLM = PrivateAttr()
    _agents: dict[str, Agent] = PrivateAttr()
    _log: RunLog = PrivateAttr()

    def __init__(self, llm: BaseLLM, **kwargs: Any):
        super().__init__(suppress_flow_events=True, **kwargs)  # no flow panels in the server console
        self._llm, self._log = llm, RunLog()
        self._agents = build_agents(llm, self._log)

    @property
    def log(self) -> RunLog:
        return self._log

    @property
    def agent_ids(self) -> list[str]:
        """Ids of this message's agents (fresh per message), to match streamed LLM text to the request."""
        return [str(a.id) for a in self._agents.values()]

    @start()
    def receive_message(self):
        if self.state.routed_to:  # an obvious message: the Managing Agent's handoff, decided without its LLM call
            self._log.add(MANAGING, "turn")
            self._log.add(MANAGING, "handoff", self.state.routed_to, content="fast route")
            self.state.previous_agent, self.state.next_agent = MANAGING, self.state.routed_to
        else:
            self.state.next_agent = MANAGING  # the Managing Agent speaks first

    async def _agent_turn(self, name: str) -> None:
        self.state.turns += 1
        self._log.handoff = None
        self._log.add(name, "turn")
        agent = self._agents[name]
        task = Task(
            description="{conversation}",  # filled from kickoff inputs: customer text is never parsed as a template
            expected_output=("Your reply to the customer (plain text, as it will appear in the chat), or a "
                             "transfer tool call if another agent should handle the message."),
            agent=agent,
        )
        crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
        conversation = _task_description(self.state.history, self.state.message, self.state.previous_agent)
        # token usage is counted per message by app.agents.usage (the LLM's own counters are shared)
        output = await crew.kickoff_async(inputs={"conversation": conversation})
        assert isinstance(output, CrewOutput)  # not a streaming crew
        if self._log.handoff:
            self.state.previous_agent, self.state.next_agent = name, self._log.handoff
        else:
            self.state.reply, self.state.speaker, self.state.next_agent = output.raw.strip(), name, None
            self._log.add(name, "reply", content=self.state.reply)

    @listen("managing")
    async def managing_turn(self):
        await self._agent_turn(MANAGING)

    @listen("order")
    async def order_turn(self):
        await self._agent_turn(ORDER)

    @listen("support")
    async def support_turn(self):
        await self._agent_turn(SUPPORT)

    @router(or_(receive_message, managing_turn, order_turn, support_turn))
    def route(self):
        if self.state.next_agent is None or self.state.turns >= get_settings().agent_max_turns:
            return "done"
        return AGENT_LABEL[self.state.next_agent]

    @listen("done")
    def finish(self):
        return self.state.reply
