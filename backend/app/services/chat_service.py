"""POST /api/chat.

    message ─► safety gate ─► valid & safe? ── no ─► refusal + safety_log.xlsx (nothing else runs)
                                    │ yes
                                    ▼
             CrewAI multi-agent crew (OpenAI key set)  or  offline keyword router

Files attached to the message are checked to belong to the user and linked to the conversation; the
agents are told about them, and an escalation from this conversation emails them to support.
If the LLM call fails in CHAT_ENGINE=auto mode, the keyword router answers instead.
"""

import logging

from app.agents import rules_router
from app.config import get_settings
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.escalations import Attachment
from app.services import safety_service, upload_service
from app.services.upload_service import StoredFile
from app.utils import short_id

log = logging.getLogger(__name__)


def attachment_note(files: list[StoredFile]) -> str:
    """What the agents read about the files sent with a message."""
    if not files:
        return ""
    names = ", ".join(f"{f.filename} ({'photo' if f.content_type.startswith('image/') else 'PDF'}, "
                      f"{f.size / 1024:.0f} KB)" for f in files)
    return (f"\n[The customer attached: {names}. The files are saved with this conversation and are emailed "
            "to the support team automatically if the case is escalated; you can't open them.]")


def _refusal(req: ChatRequest, verdict: safety_service.SafetyVerdict) -> ChatResponse:
    return ChatResponse(
        message_id=short_id("msg_"), reply=verdict.reply, agent="managing", tool="safety_gate",
        intent=f"blocked_{verdict.category}", safety=verdict.category, route=["safety_gate"],
        engine="agents" if get_settings().use_agents else "rules",
        suggestions=["Where is my order?", "Return policy", "Talk to a human"],
    )


async def handle_message(req: ChatRequest) -> ChatResponse:
    settings = get_settings()
    if settings.safety_gate:
        verdict = safety_service.check(req.message)
        if not verdict.ok:
            log.info("Safety gate refused a message: %s/%s", verdict.category, verdict.rule)
            safety_service.log_blocked(verdict, req.message, req.conversation_id)
            return _refusal(req, verdict)

    files = upload_service.link_to_conversation(req.attachment_ids, req.conversation_id) if req.attachment_ids else []
    response = await _answer(req, files)
    return response.model_copy(update={"files": [Attachment(**f.public()) for f in files]})


async def _answer(req: ChatRequest, files: list[StoredFile]) -> ChatResponse:
    settings = get_settings()
    if settings.use_agents:
        from app.agents.runner import run_chat  # imports CrewAI only when it's used

        try:
            return await run_chat(req, note=attachment_note(files))
        except Exception:
            if settings.chat_engine == "agents":
                raise
            log.exception("Agent crew failed; answering with the keyword router instead")
    response = rules_router.route(req)
    if files:
        response = response.model_copy(update={"reply": response.reply + (
            " I've saved your attachment with this conversation: it's included automatically if you contact "
            "our support team.")})
    return response
