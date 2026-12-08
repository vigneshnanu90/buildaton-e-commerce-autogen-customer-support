"""Tools the agents can call. Each one is a thin wrapper over a service in app/services.

app/agents/crew.py turns them into CrewAI tools, which build the tool schema from the function
name, type hints and docstring, so the docstrings are written for the model. Every tool returns a
JSON string: the data on success, or {"error": "..."} that the agent can explain to the customer.
"""

import json
from collections.abc import Callable
from contextvars import ContextVar
from typing import Literal, Any

from pydantic import BaseModel, ValidationError

from app.config import get_settings
from app.errors import ConflictError, DetailedConflictError, NotFoundError, StoreUnavailableError
from app.schemas.escalations import EscalationRequest
from app.schemas.faqs import FaqCategory, FaqCreate
from app.schemas.orders import Order, OrderCreate, OrderStatus, OrderUpdate, PaymentStatus
from app.services import cart_service, catalog_service, escalation_service, faq_service, orders_service
from app.services.orders_service import AFTER_SHIPPING_ADDRESS, AFTER_SHIPPING_CANCEL
from app.users import current_user
from app.utils import is_overdue, relative_day

# The chat's conversation_id, so an escalation sent from a tool carries the files attached in that chat.
CONVERSATION: ContextVar[str | None] = ContextVar("conversation_id", default=None)


def _order_view(order: Order) -> dict:
    """The order plus facts the model shouldn't have to work out: day-accurate dates and what the
    customer can still do (policy wording from the FAQ documents)."""
    data = order.model_dump()
    delivered = next((e.at for e in order.timeline if e.status == "delivered" and not e.estimated), None)
    data["eta_text"] = relative_day(order.eta)
    if is_overdue(order.status, order.eta):  # say so plainly instead of "expected yesterday"
        data["eta_text"] += ": past its expected day, so it's running late; no new date yet"
    data["delivered_text"] = relative_day(delivered)
    if order.status in ("placed", "processing"):
        data["customer_can"] = ["change the shipping address", "change the quantity", "cancel the order"]
    elif order.status == "cancelled":
        data["customer_can"] = ["place a new order"]
    else:
        data["customer_cannot"] = ["change the shipping address", "change the quantity", "cancel the order"]
        data["customer_can"] = (
            (["nothing more: it was returned and refunded"] if order.payment_status == "refunded"
             else ["start a return within 30 days of delivery", "ask for an exchange"]) if order.status == "delivered"
            else [f"for a new address: {AFTER_SHIPPING_ADDRESS}", f"instead of cancelling: {AFTER_SHIPPING_CANCEL}"])
    data["payment_note"] = {
        "pending": "Not paid yet (cash on delivery is paid to the courier at delivery).",
        "failed": "The payment failed, so the order is on hold until it is paid. Offer to connect them with support.",
        "refunded": "The payment was refunded to the original payment method.",
    }.get(order.payment_status or "")
    if not order.tracking_number:
        data["tracking_note"] = "No tracking number yet: it is added when the order ships."
    return data


# Order fields the model never needs: the card under the reply shows them (they stay in the run log,
# which builds the cards), and the customer is always the signed-in one.
_CARD_ONLY = ("product_image", "customer_email")
# In a list of orders the model picks one and names it; get_order gives the full detail when needed.
_LIST_ONLY_KEEP = ("order_id", "product_name", "quantity", "total", "status", "eta_text", "delivered_text",
                   "payment_status", "carrier", "tracking_number", "customer_can")


def _compact_order(data: dict, in_list: bool) -> dict:
    if in_list:
        return {k: data[k] for k in _LIST_ONLY_KEEP if data.get(k) is not None}
    out = {k: v for k, v in data.items() if k not in _CARD_ONLY and k != "timeline" and v is not None}
    # the timeline as one line per step reached: "Shipped: 2026-12-04"
    out["history"] = [f"{e['label']}: {(e['at'] or '')[:10]}" for e in data.get("timeline", [])
                      if e.get("at") and not e.get("estimated")]
    return out


def for_model(content: str) -> str:
    """What the agent reads from a tool result. Orders are cut down to what it needs to answer: tool
    results are resent on every later LLM call of the turn, so a full order (timeline, image, email)
    costs tokens again and again. The full result still goes to the run log for the UI cards."""
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return content
    if isinstance(data, dict) and "order_id" in data and "timeline" in data:
        data = _compact_order(data, in_list=False)
    elif isinstance(data, list) and data and all(isinstance(o, dict) and "timeline" in o for o in data):
        data = [_compact_order(o, in_list=len(data) > 1) for o in data]
    else:
        return content
    return json.dumps(data, ensure_ascii=False)


def _dump(value: Any) -> Any:
    if isinstance(value, Order):
        return _order_view(value)
    if isinstance(value, BaseModel):
        return value.model_dump()
    if isinstance(value, list):
        return [_dump(v) for v in value]
    return value


def _run(action: Callable[[], Any]) -> str:
    try:
        return json.dumps(_dump(action()), ensure_ascii=False)
    except DetailedConflictError as e:  # out of stock (+ substitutes), duplicate ticket (+ the open ticket)
        return json.dumps({"error": str(e), **e.extra}, ensure_ascii=False)
    except (NotFoundError, ConflictError, StoreUnavailableError, ValidationError) as e:
        return json.dumps({"error": str(e)})


def _product_id(product: str) -> str:
    """Accept a product ID (P-3001) or a name ('packing cubes')."""
    text = product.strip()
    if text.upper().startswith("P-"):
        return text.upper()
    match = catalog_service.find_product_in_text(text)
    if not match:
        close = catalog_service.search_products(text, limit=5)
        hint = f" Closest: {', '.join(f'{p.name} ({p.product_id})' for p in close)}." if close else ""
        raise NotFoundError(f"No product matches '{product}'.{hint} Use list_products to search the catalog.")
    return match.product_id


def _customer_email() -> str:
    return current_user().email


# ---- Order Agent: orders (.xlsx) ------------------------------------------------------------

def get_order(order_id: str) -> str:
    """Get one order with its status, ETA, shipping address and timeline. order_id looks like NV558721."""
    return _run(lambda: orders_service.get_order(order_id))


def list_my_orders() -> str:
    """List the signed-in customer's orders, newest first."""
    return _run(lambda: orders_service.list_orders(_customer_email()))


def find_orders(query: str = "", status: list[OrderStatus] | None = None,
                payment_status: list[PaymentStatus] | None = None) -> str:
    """Search the signed-in customer's orders in the orders workbook when they don't give an order ID:
    by product ("my headphones order"), product description, tracking number, carrier or payment method,
    and/or filter by one or more order statuses or payment statuses. Examples: on the way = status
    ["shipped", "out_for_delivery"]; not paid yet = payment_status ["pending", "failed"]; payment
    problem = ["failed", "pending"]; open orders = ["placed", "processing", "shipped", "out_for_delivery"].
    Returns matching orders (with product description, payment and tracking details), best match first."""
    return _run(lambda: orders_service.search_orders(_customer_email(), query, status, payment_status))


def place_order(product: str, quantity: int = 1, shipping_address: str | None = None) -> str:
    """Place a new order for a product (product ID like P-3001, or its name). Only when the customer clearly
    asks to buy. Out-of-stock products return an error with substitutes from other brands."""
    return _run(lambda: orders_service.create_order(OrderCreate(
        product_id=_product_id(product), quantity=quantity,
        customer_email=_customer_email(), shipping_address=shipping_address)))


def update_shipping_address(order_id: str, address: str) -> str:
    """Change the shipping address of an order. Only possible before the order ships."""
    return _run(lambda: orders_service.update_order(order_id, OrderUpdate(shipping_address=address)))


def cancel_order(order_id: str) -> str:
    """Cancel an order. Only possible before it ships; after that the customer must start a return."""
    return _run(lambda: orders_service.cancel_order(order_id))


def delete_order(order_id: str) -> str:
    """Delete an order record from the order history (removes its rows from the orders workbook).
    Only when the customer explicitly asks to remove or delete the order; to stop an order, use cancel_order."""
    def action():
        order = orders_service.delete_order(order_id)
        return {"deleted": True, "order_id": order.order_id, "product_name": order.product_name,
                "status_before": order.status,
                "note": "The record is gone from the order history. It does not cancel, refund or stop a delivery."}
    return _run(action)


# ---- Order Agent: cart (append) -------------------------------------------------------------

def view_cart() -> str:
    """Show the cart: items (with item_id), quantities and subtotal."""
    return _run(cart_service.get_cart)


def list_products(query: str = "", category: str | None = None, in_stock_only: bool = False) -> str:
    """Search the 200-product catalog by words (product type, brand or name, e.g. "headphones", "Sonora",
    "yoga mat") and/or category (Bags, Electronics, Footwear, Clothing, Accessories, Fitness, Home, Outdoors).
    Returns up to 12 products, best match first, with ID, brand, price, stock and in_stock."""
    return _run(lambda: catalog_service.search_products(query, category, True if in_stock_only else None, limit=12))


def find_substitutes(product: str) -> str:
    """Similar products from other brands that are in stock (same product type, closest price first).
    Use it when a product is out of stock or the customer asks for an alternative. product: ID or name."""
    def action():
        p = catalog_service.get_product(_product_id(product))
        subs = catalog_service.find_substitutes(p.product_id)
        return {"product": p.model_dump(), "in_stock": p.in_stock, "substitutes": [s.model_dump() for s in subs]}
    return _run(action)


def add_to_cart(product: str, quantity: int = 1) -> str:
    """Add a product to the cart (product ID like P-3001, or its name such as 'power bank'). Returns the
    updated cart. An out-of-stock product returns an error with in-stock substitutes from other brands:
    offer those, and add one only if the customer picks it."""
    return _run(lambda: cart_service.add_item(_product_id(product), quantity))


def set_cart_quantity(item: str, quantity: int) -> str:
    """Set the quantity of a cart item, given its item_id or product name. Quantity 0 removes it."""
    return _run(lambda: cart_service.set_quantity(_cart_item_id(item), quantity))


def remove_from_cart(item: str) -> str:
    """Remove an item from the cart, given its item_id or product name."""
    return _run(lambda: cart_service.remove_item(_cart_item_id(item)))


def _cart_item_id(item: str) -> str:
    cart = cart_service.get_cart()
    text = item.strip().lower()
    for i in cart.items:
        if text in (i.item_id.lower(), i.product_id.lower()) or text in i.name.lower():
            return i.item_id
    words = [w for w in text.split() if len(w) > 3]
    for i in cart.items:
        if any(w in i.name.lower() for w in words):
            return i.item_id
    raise NotFoundError(f"'{item}' is not in the cart")


# ---- Support Agent: FAQ knowledge base (RAG) + Gmail escalation -----------------------------

NEXT_STEP = {
    "strong": "matches[0] answers it: answer from it, then call record_answer with based_on=\"faq\".",
    "weak": ("Related FAQs only. If matches[0] answers exactly what was asked, answer from it (based_on=\"faq\"). "
             "Otherwise it is a NEW question: answer from general shopping knowledge (based_on="
             "\"general_knowledge\") or, if it needs a NovaShop fact you don't have, use based_on=\"unknown\"."),
    "none": ("NEW question. Answer from general shopping knowledge (based_on=\"general_knowledge\") or, if it "
             "needs a NovaShop fact you don't have, use based_on=\"unknown\"."),
}


def search_faqs(query: str) -> str:
    """Search the store's FAQ knowledge base (vector + keyword search). Pass the customer's question
    in their own words. Returns the closest FAQs with similarity scores and a verdict:
    match = "strong" (answer from it), "weak" (related, maybe not the same question) or "none"."""
    def action():
        matches, embedder = faq_service.semantic_search(query, k=get_settings().rag_top_k)
        label, related = faq_service.verdict(query, matches, embedder)
        return {
            "match": label, "best_score": matches[0].score if matches else 0.0, "embedder": embedder.name,
            "matches": [m.model_dump() for m in related],
            "next_step": NEXT_STEP[label],
        }
    return _run(action)


AnswerBasis = Literal["faq", "general_knowledge", "unknown", "off_topic"]


def record_answer(question: str, answer: str, based_on: AnswerBasis, category: FaqCategory) -> str:
    """Call once for every customer question, after search_faqs and before you reply. It records what your
    answer is based on; general-knowledge answers are added to the FAQ knowledge base (vector store) so
    the next customer gets them from search_faqs.
    based_on: "faq" = a returned FAQ answers it; "general_knowledge" = a general shopping answer that
    contains no NovaShop-specific facts (no prices, fees, time limits, locations or policies not in the
    FAQs); "unknown" = it needs a NovaShop fact you don't have; "off_topic" = not about shopping or the store
    at all (trivia, homework, general facts), which never belongs in the store's FAQ.
    Whether NovaShop offers, has, sells or does something (a discount, a phone line, a store, in-store
    pickup, a product type, price matching) is a NovaShop fact: if no FAQ says so, it is "unknown", never
    "general_knowledge". An answer that says the FAQs don't mention something is "unknown" too.
    question: the customer's question in general form (no names, order IDs or personal data)."""
    if based_on == "faq":
        return json.dumps({"based_on": based_on, "saved": False, "next_step": "Reply with the FAQ answer."})
    if based_on == "off_topic":
        return json.dumps({"based_on": based_on, "saved": False, "next_step": (
            "Don't answer it. Say briefly that you can help with NovaShop orders, the cart, returns, shipping, "
            "payments and products.")})
    if based_on == "unknown":
        return json.dumps({"based_on": based_on, "saved": False, "next_step": (
            "Don't guess. Tell the customer you can't confirm that, then call show_escalation_form so the "
            "support team can answer by email.")})

    def action():
        result = faq_service.add_learned_faq(FaqCreate(question=question, answer=answer, category=category))
        return {**result.model_dump(), "based_on": based_on, "saved": result.created,
                "next_step": "Reply with your answer." if result.created
                else "An equivalent FAQ already exists: reply with that FAQ's answer."}
    return _run(action)


def show_escalation_form(order_id: str | None = None, reason: str | None = None) -> str:
    """Show the customer a pre-filled form to contact a human agent (sent to support by Gmail).
    Use this when the customer wants a person, is unhappy, or the FAQs can't solve the problem.
    If a ticket for the same order was opened in the last 24 hours, no form is shown: the result has
    existing_ticket, and you tell the customer that ticket is already with the team."""
    existing = escalation_service.find_duplicate(_customer_email(), order_id, reason) if order_id else None
    if existing:
        return json.dumps({
            "escalation_form": False, "existing_ticket": existing.model_dump(), "order_id": order_id,
            "status": (f"Not shown: ticket {existing.ticket_id} for order {order_id.upper()} was opened less than "
                       f"{get_settings().escalation_dedupe_hours} hours ago and the team replies by email "
                       f"{existing.expected_response}. Tell the customer that, with the ticket number; a second "
                       "ticket for the same issue isn't allowed. The ticket card is shown under your reply."),
        })
    return json.dumps({
        "escalation_form": True, "order_id": order_id, "reason": reason,
        "status": "Form shown to the customer under your reply. Nothing has been sent yet: the customer reviews "
                  "it and presses Send. The support team then replies by email within 24 hours.",
    })


def escalate_to_human(subject: str, message: str, order_id: str | None = None) -> str:
    """Send the case to the human support team by email right away, on behalf of the signed-in customer.
    Use only when the customer explicitly asks you to send it now; otherwise use show_escalation_form.
    Files the customer attached in this chat are emailed with it. A second ticket for the same issue within
    24 hours is refused: the error names the open ticket."""
    user = current_user()
    return _run(lambda: escalation_service.create_escalation(EscalationRequest(
        name=user.name, email=user.email, subject=subject, message=message, order_id=order_id,
        conversation_id=CONVERSATION.get())))


ORDER_TOOLS = [get_order, list_my_orders, find_orders, place_order, update_shipping_address, cancel_order, delete_order,
               view_cart, list_products, find_substitutes, add_to_cart, set_cart_quantity, remove_from_cart]
SUPPORT_TOOLS = [search_faqs, record_answer, show_escalation_form, escalate_to_human]

# Which data source each tool uses (shown in the UI's "Behind the reply" trace).
TOOL_SOURCE = {
    **{f.__name__: "orders_xlsx" for f in (get_order, list_my_orders, find_orders, place_order,
                                                   update_shipping_address, cancel_order, delete_order)},
    **{f.__name__: "cart" for f in (view_cart, list_products, find_substitutes, add_to_cart, set_cart_quantity,
                                    remove_from_cart)},
    "search_faqs": "faq_docs",
    "record_answer": "faq_docs",
    "show_escalation_form": "gmail_escalation",
    "escalate_to_human": "gmail_escalation",
}
