"""Offline fallback for POST /api/chat: a keyword router that imitates the agents' routing.

Used when no OpenAI key is configured (CHAT_ENGINE=auto) or CHAT_ENGINE=rules, and if the
LLM call fails. It calls the same services as the agents' tools, on the same xlsx data.
"""

import re

from app.config import get_settings
from app.errors import NotFoundError
from app.schemas.chat import (
    CartAttachment, ChatRequest, ChatResponse, EscalationFormAttachment, FaqAttachment, OrderAttachment,
)
from app.schemas.orders import STATUS_LABEL
from app.services import cart_service, catalog_service, faq_service, orders_service
from app.utils import day_only, money, short_id

ESCALATE = re.compile(r"(human|agent|person|escalat|complain|speak|talk to|contact support|email support)")
CART = re.compile(r"(cart|basket|add .* to|checkout)")
ORDER = re.compile(r"(order|track|deliver|shipping status|where is my|package|arriv)")
ORDER_ID = re.compile(r"NV\d{6}")
GREETING = re.compile(r"^(hi|hello|hey)\b")


def _escalate(base: dict, order_id: str | None) -> ChatResponse:
    return ChatResponse(
        **base, agent="support", tool="gmail_escalation", intent="escalate",
        reply="I can pass this to our support team. They'll get the full chat by email and reply within 24 hours. "
              "Check the details below and send when ready.",
        attachments=[EscalationFormAttachment(order_id=order_id)],
    )


def _cart(base: dict, m: str) -> ChatResponse:
    if re.search(r"\b(remove|delete|take out)\b", m):
        cart = cart_service.get_cart()
        item = next((i for i in cart.items if any(w in m for w in i.name.lower().split() if len(w) > 3)), None)
        if item:
            cart = cart_service.remove_item(item.item_id)
            return ChatResponse(**base, agent="order", tool="cart", intent="cart_remove",
                                reply=f"Removed {item.name} from your cart. Your subtotal is now {money(cart.subtotal, cart.currency)}.",
                                attachments=[CartAttachment(cart=cart)], suggestions=["Show my cart", "Where is my order?"])

    if "add" in m:
        product = catalog_service.find_product_in_text(m)
        if product:
            cart = cart_service.add_item(product.product_id, 1)
            return ChatResponse(**base, agent="order", tool="cart", intent="cart_add",
                                reply=f"Added {product.name} to your cart. Your subtotal is now {money(cart.subtotal, cart.currency)}.",
                                attachments=[CartAttachment(cart=cart)],
                                suggestions=["Checkout help", "Remove an item", "Where is my order?"])

    cart = cart_service.get_cart()
    count = sum(i.quantity for i in cart.items)
    return ChatResponse(**base, agent="order", tool="cart", intent="cart_view",
                        reply=f"You have {count} item{'s' if count != 1 else ''} in your cart ({money(cart.subtotal, cart.currency)}).",
                        attachments=[CartAttachment(cart=cart)],
                        suggestions=["Add packing cubes to my cart", "Add a power bank to my cart", "Shipping cost?"])


def _order(base: dict, order_id: str | None) -> ChatResponse:
    email = get_settings().default_customer_email
    try:
        order = orders_service.get_order(order_id) if order_id else orders_service.find_active_order(email)
    except NotFoundError:
        order = None
    if not order:
        reply = (f"I couldn't find order {order_id}. Order IDs look like NV558721. Could you check it?"
                 if order_id else "You have no open orders right now.")
        return ChatResponse(**base, agent="order", tool="orders_xlsx", intent="order_status", reply=reply,
                            suggestions=["Show my orders", "Talk to a human"])

    if order.status == "delivered":
        delivered = next((e.at for e in reversed(order.timeline) if e.status == "delivered"), None)
        when = f"It was delivered on {day_only(delivered)}."
    elif order.status == "cancelled":
        when = "It was cancelled."
    else:
        when = f"It's {STATUS_LABEL[order.status].lower()} and expected {day_only(order.eta)}."
    return ChatResponse(**base, agent="order", tool="orders_xlsx", intent="order_status",
                        reply=f"Your order #{order.order_id} ({order.product_name}). {when}",
                        attachments=[OrderAttachment(order=order)],
                        suggestions=["Change my address", "Return this item", "Talk to a human"])


def route(req: ChatRequest) -> ChatResponse:
    m = req.message.lower().strip()
    order_id = (ORDER_ID.search(req.message.upper()) or [None])[0]
    base = {"message_id": short_id("msg_"), "engine": "rules"}

    if ESCALATE.search(m):
        return _escalate(base, order_id)                       # Support Agent -> Gmail escalation
    if CART.search(m):
        return _cart(base, m)                                  # Order Agent -> cart (append)
    if order_id or ORDER.search(m):
        return _order(base, order_id)                          # Order Agent -> orders (.xlsx)

    hits = faq_service.search_faqs(m, limit=3)                 # Support Agent -> FAQ documents
    if hits and not GREETING.search(m):
        return ChatResponse(**base, agent="support", tool="faq_docs", intent="faq", reply=hits[0].answer,
                            attachments=[FaqAttachment(faqs=hits)],
                            suggestions=["That didn't help, talk to a human", "Where is my order?"])

    name = get_settings().default_customer_name                # Managing Agent fallback
    return ChatResponse(**base, agent="managing", tool="router", intent="smalltalk",
                        reply=f"Hi {name}! I can track orders, manage your cart, answer questions from our help docs, "
                              "or hand you to a person. What do you need?",
                        suggestions=["Is my order on the way?", "Show my cart", "Return policy", "Talk to a human"])
