"""POST /api/chat.

    message ─► safety gate ─► valid & safe? ── no ─► refusal + safety_log.xlsx (nothing else runs)
                                    │ yes
                                    ▼
             CrewAI multi-agent crew (OpenAI key set)  or  offline keyword router

Files attached to the message are checked to belong to the user and linked to the conversation; the
agents are told about them, and an escalation from this conversation emails them to support.
If the LLM call fails in CHAT_ENGINE=auto mode, the keyword router answers instead.
"""

import asyncio
import logging
import time

from app.agents import rules_router
from app.config import get_settings
from app.middleware import REQUEST_ID
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.escalations import Attachment
from app.services import safety_service, upload_service
from app.services.upload_service import StoredFile
from app.users import current_user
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


def _log_summary(req: ChatRequest, response: ChatResponse, started: float, fallback: bool) -> None:
    """One line per chat message, easy to grep or ship to a log tool (no message text: it may hold PII)."""
    usage = response.usage
    log.info(
        "chat request_id=%s user=%s conversation=%s engine=%s route=%s tool=%s intent=%s safety=%s "
        "fallback=%s files=%d latency_ms=%d tokens=%s llm_calls=%s",
        REQUEST_ID.get(), current_user().user_id, req.conversation_id, response.engine,
        ">".join(response.route) or "-", response.tool or "-", response.intent or "-", response.safety or "-",
        fallback, len(response.files), (time.perf_counter() - started) * 1000,
        usage.total_tokens if usage else "-", usage.llm_calls if usage else "-",
    )


async def handle_message(req: ChatRequest) -> ChatResponse:
    settings = get_settings()
    started = time.perf_counter()
    if settings.safety_gate:
        verdict = safety_service.check(req.message)
        if verdict.ok and settings.safety_moderation:
            verdict = await asyncio.to_thread(safety_service.moderate, req.message)
        if not verdict.ok:
            log.info("Safety gate refused a message: %s/%s", verdict.category, verdict.rule)
            safety_service.log_blocked(verdict, req.message, req.conversation_id)
            response = _refusal(req, verdict)
            _log_summary(req, response, started, fallback=False)
            return response

    files = upload_service.link_to_conversation(req.attachment_ids, req.conversation_id) if req.attachment_ids else []
    response, fallback = await _answer(req, files)
    response = response.model_copy(update={"files": [Attachment(**f.public()) for f in files]})
    _log_summary(req, response, started, fallback)
    return response


async def _answer(req: ChatRequest, files: list[StoredFile]) -> tuple[ChatResponse, bool]:
    """The reply, and whether the keyword router stood in for the agents (fallback)."""
    settings = get_settings()
    fallback = False
    if settings.use_agents:
        from app.agents.runner import conversations, run_chat  # imports CrewAI only when it's used

        # "Where is order NV558721?" needs one lookup, not three OpenAI calls: answer it from orders.xlsx
        quick = None if files or not settings.quick_order_status else rules_router.quick_order_status(req)
        if quick:
            await conversations.append(f"{current_user().user_id}:{req.conversation_id}",
                                       ("user", req.message), ("assistant", quick.reply))
            return quick, False
        try:
            return await run_chat(req, note=attachment_note(files)), False
        except Exception as e:
            if settings.chat_engine == "agents":
                raise
            if isinstance(e, TimeoutError):
                log.warning("Agent crew took longer than CHAT_TIMEOUT_S=%gs; answering with the keyword router",
                            settings.chat_timeout_s)
            else:
                log.exception("Agent crew failed; answering with the keyword router instead")
            fallback = True
    response = rules_router.route(req)
    if files:
        response = response.model_copy(update={"reply": response.reply + (
            " I've saved your attachment with this conversation: it's included automatically if you contact "
            "our support team.")})
    return response, fallback
