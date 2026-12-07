"""Runs the AutoGen team for one chat message and turns the run into a ChatResponse for the UI.

- Each request builds a fresh Swarm, so the Managing Agent always speaks first.
- The conversation so far (last N turns, kept in memory per conversation_id) is passed in as the task.
- Tool results become UI attachments (order / cart / FAQ / escalation cards); the agent that wrote the
  final text and the last tool used fill `agent` and `tool`, which drive the "Behind the reply" trace.
"""

import asyncio
import json
import re
import logging
from collections import OrderedDict, deque
from functools import lru_cache

from autogen_agentchat.messages import HandoffMessage, TextMessage, ToolCallExecutionEvent
from autogen_core.models import ChatCompletionClient
from autogen_ext.models.openai import OpenAIChatCompletionClient
from pydantic import ValidationError

from app.agents.team import AGENT_LABEL, MANAGING, build_team
from app.agents.tools import TOOL_SOURCE
from app.config import get_settings
from app.schemas.cart import Cart
from app.schemas.chat import (
    CartAttachment, ChatRequest, ChatResponse, EscalationFormAttachment, EscalationTicketAttachment,
    FaqAttachment, KnowledgeSavedAttachment, OrderAttachment,
)
from app.schemas.escalations import EscalationTicket
from app.schemas.faqs import Faq
from app.schemas.orders import Order
from app.utils import short_id

log = logging.getLogger(__name__)

SUGGESTIONS = {
    "orders_xlsx": ["Change my address", "Return this item", "Talk to a human"],
    "cart": ["Add a power bank to my cart", "Remove an item", "Where is my order?"],
    "faq_docs": ["That didn't help, talk to a human", "Where is my order?"],
    "gmail_escalation": ["Where is my order?", "Return policy"],
    None: ["Is my order on the way?", "Show my cart", "Return policy", "Talk to a human"],
}


@lru_cache
def get_model_client() -> ChatCompletionClient:
    s = get_settings()
    kwargs = {"model": s.openai_model, "api_key": s.openai_api_key, "parallel_tool_calls": False}
    if s.openai_base_url:
        kwargs["base_url"] = s.openai_base_url
    return OpenAIChatCompletionClient(**kwargs)


# ---- conversation memory ----------------------------------------------------------------------

class ConversationStore:
    """In-memory history: conversation_id -> recent (role, text) pairs. Least recently used is dropped first."""

    def __init__(self, max_conversations: int = 500):
        self._data: OrderedDict[str, deque[tuple[str, str]]] = OrderedDict()
        self._max = max_conversations
        self._lock = asyncio.Lock()

    async def get(self, conversation_id: str) -> list[tuple[str, str]]:
        async with self._lock:
            return list(self._data.get(conversation_id, ()))

    async def append(self, conversation_id: str, *turns: tuple[str, str]) -> None:
        async with self._lock:
            history = self._data.pop(conversation_id, None) or deque(maxlen=2 * get_settings().chat_history_turns)
            history.extend(turns)
            self._data[conversation_id] = history
            while len(self._data) > self._max:
                self._data.popitem(last=False)


conversations = ConversationStore()


# ---- run -> ChatResponse ----------------------------------------------------------------------

def _json(content: str) -> dict:
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _attachment(tool: str, content: str):
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict) and data.get("error"):
        return []
    try:
        if tool in ("get_order", "place_order", "update_shipping_address", "cancel_order"):
            return [OrderAttachment(order=Order.model_validate(data))]
        if tool in ("list_my_orders", "find_orders"):
            return [OrderAttachment(order=Order.model_validate(o)) for o in data]  # narrowed in _to_response
        if tool in ("view_cart", "add_to_cart", "set_cart_quantity", "remove_from_cart"):
            return [CartAttachment(cart=Cart.model_validate(data))]
        if tool == "search_faqs" and data.get("matches"):
            return [FaqAttachment(faqs=[Faq.model_validate(f) for f in data["matches"]],
                                  match=data["match"], retrieval="vector")]
        if tool == "record_answer" and data.get("faq"):
            return [KnowledgeSavedAttachment(faq=Faq.model_validate(data["faq"]), created=data["created"])]
        if tool == "show_escalation_form":
            return [EscalationFormAttachment(order_id=data.get("order_id"))]
        if tool == "escalate_to_human":
            return [EscalationTicketAttachment(ticket=EscalationTicket.model_validate(data))]
    except ValidationError:
        log.warning("Tool %s returned data that doesn't fit its UI card", tool)
    return []


LIST_TOOLS = ("list_my_orders", "find_orders")


def _mentioned(order: Order, reply: str) -> bool:
    """Does the reply talk about this order (its ID, or most of its product name)?"""
    text = reply.lower()
    if order.order_id.lower() in text:
        return True
    words = [w for w in re.findall(r"[a-z]+", order.product_name.lower()) if len(w) > 2 and w not in ("set", "pack", "for")]
    return bool(words) and sum(w in text for w in words) >= min(2, len(words))


def _to_response(messages) -> ChatResponse:
    route: list[str] = []
    last_tool: str | None = None
    attachments: dict[str, object] = {}  # one card per kind (orders by id); later results win
    reply, speaker = None, MANAGING
    answered_from_faq = True
    listed: list[str] = []      # order cards that came from a list/search, not a single-order lookup
    deleted: set[str] = set()

    for m in messages:
        if m.source in AGENT_LABEL and (not route or route[-1] != m.source):
            route.append(m.source)
        if isinstance(m, ToolCallExecutionEvent):
            for result in m.content:
                if result.is_error or result.name.startswith("transfer_to_"):  # handoffs aren't data tools
                    continue
                last_tool = result.name
                if result.name == "record_answer":
                    answered_from_faq = _json(result.content).get("based_on") == "faq"
                if result.name == "delete_order" and _json(result.content).get("deleted"):
                    deleted.add(f"order:{_json(result.content)['order_id']}")
                for a in _attachment(result.name, result.content):
                    key = f"order:{a.order.order_id}" if a.type == "order" else a.type
                    if result.name in LIST_TOOLS:
                        if key not in attachments:
                            listed.append(key)
                    elif key in listed:
                        listed.remove(key)  # looked up on its own: always show it
                    attachments.pop(key, None)
                    attachments[key] = a
        elif isinstance(m, TextMessage) and m.source in AGENT_LABEL:
            reply, speaker = m.content, m.source
        elif isinstance(m, HandoffMessage):
            speaker = m.target

    for key in deleted:  # no card for an order that no longer exists
        attachments.pop(key, None)
    if listed:  # from a list/search: show the orders the reply talks about, else the first three
        keep = [k for k in listed if k in attachments and _mentioned(attachments[k].order, reply or "")]
        keep = keep or [k for k in listed if k in attachments][:3]
        for k in listed:
            if k not in keep:
                attachments.pop(k, None)
    if not answered_from_faq and "faq" in attachments:  # the FAQs shown were only related, not the answer
        attachments["faq"] = attachments["faq"].model_copy(update={"used": False})
    source = TOOL_SOURCE.get(last_tool) if last_tool else None
    if source is None and speaker == MANAGING:
        source = "router"
    return ChatResponse(
        message_id=short_id("msg_"),
        reply=reply or "Sorry, I couldn't finish that. Could you rephrase, or ask to talk to a human?",
        agent=AGENT_LABEL[speaker],
        tool=source,
        intent=last_tool or ("smalltalk" if speaker == MANAGING else None),
        attachments=list(attachments.values()),
        suggestions=SUGGESTIONS.get(None if source == "router" else source, SUGGESTIONS[None]),
        engine="agents",
        route=route,
    )


async def run_chat(req: ChatRequest, model_client: ChatCompletionClient | None = None) -> ChatResponse:
    history = await conversations.get(req.conversation_id)
    task = [TextMessage(content=text, source=role) for role, text in history]
    task.append(TextMessage(content=req.message, source="user"))

    team = build_team(model_client or get_model_client())
    result = await team.run(task=task)
    response = _to_response(result.messages[len(task):])

    await conversations.append(req.conversation_id, ("user", req.message), ("assistant", response.reply))
    return response
