from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.cart import Cart
from app.schemas.escalations import EscalationTicket
from app.schemas.faqs import Faq
from app.schemas.orders import Order

AgentName = Literal["managing", "order", "support"]
AgentTool = Literal["cart", "orders_xlsx", "faq_docs", "gmail_escalation", "router"]


class OrderAttachment(BaseModel):
    type: Literal["order"] = "order"
    order: Order


class CartAttachment(BaseModel):
    type: Literal["cart"] = "cart"
    cart: Cart


class FaqAttachment(BaseModel):
    type: Literal["faq"] = "faq"
    faqs: list[Faq]  # with similarity scores when they came from a vector search
    match: Literal["strong", "weak", "none"] | None = None  # RAG verdict for the best match
    retrieval: Literal["vector", "keyword"] | None = None
    used: bool = True  # False when the agent's answer didn't come from these FAQs (they're only related)


class KnowledgeSavedAttachment(BaseModel):
    """A new question/answer the Support Agent added to the FAQ knowledge base."""
    type: Literal["knowledge_saved"] = "knowledge_saved"
    faq: Faq
    created: bool  # False = an equivalent question already existed, nothing added


class EscalationFormAttachment(BaseModel):
    type: Literal["escalation_form"] = "escalation_form"
    order_id: str | None = None


class EscalationTicketAttachment(BaseModel):
    type: Literal["escalation_ticket"] = "escalation_ticket"
    ticket: EscalationTicket


ChatAttachment = Annotated[
    OrderAttachment | CartAttachment | FaqAttachment | EscalationFormAttachment | EscalationTicketAttachment
    | KnowledgeSavedAttachment,
    Field(discriminator="type"),
]


class ChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1)
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    message_id: str
    reply: str
    agent: AgentName  # which agent produced the answer
    tool: AgentTool | None = None  # which data source / action it used
    intent: str | None = None
    attachments: list[ChatAttachment] = []
    suggestions: list[str] = []
    engine: Literal["agents", "rules"] = "rules"  # who produced this reply
    route: list[str] = []  # agents that took part, in order, e.g. ["managing_agent", "order_agent"]
