"""POST /api/chat: the AutoGen multi-agent team when an OpenAI key is configured,
otherwise (or if the LLM call fails in "auto" mode) the offline keyword router."""

import logging

from app.agents import rules_router
from app.config import get_settings
from app.schemas.chat import ChatRequest, ChatResponse

log = logging.getLogger(__name__)


async def handle_message(req: ChatRequest) -> ChatResponse:
    settings = get_settings()
    if settings.use_agents:
        from app.agents.runner import run_chat  # imports AutoGen only when it's used

        try:
            return await run_chat(req)
        except Exception:
            if settings.chat_engine == "agents":
                raise
            log.exception("Agent team failed; answering with the keyword router instead")
    return rules_router.route(req)
