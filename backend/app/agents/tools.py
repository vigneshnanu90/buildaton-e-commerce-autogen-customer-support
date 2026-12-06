"""Tools the agents can call. Each one is a thin wrapper over a service in app/services.

AutoGen builds the tool schema from the function name, type hints and docstring, so the
docstrings are written for the model. Every tool returns a JSON string: the data on success,
or {"error": "..."} that the agent can explain to the customer.
"""

import json
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from app.config import get_settings
from app.errors import ConflictError, NotFoundError, StoreUnavailableError
from app.schemas.escalations import EscalationRequest
from app.schemas.orders import Order, OrderCreate, OrderUpdate
from app.services import cart_service, catalog_service, escalation_service, faq_service, orders_service
from app.services.orders_service import AFTER_SHIPPING_ADDRESS, AFTER_SHIPPING_CANCEL
from app.utils import relative_day


def _order_view(order: Order) -> dict:
    """The order plus facts the model shouldn't have to work out: day-accurate dates and what the
    customer can still do (policy wording from the FAQ documents)."""
    data = order.model_dump()
    delivered = next((e.at for e in order.timeline if e.status == "delivered" and not e.estimated), None)
    data["eta_text"] = relative_day(order.eta)
    data["delivered_text"] = relative_day(delivered)
    if order.status in ("placed", "processing"):
        data["customer_can"] = ["change the shipping address", "change the quantity", "cancel the order"]
    elif order.status == "cancelled":
        data["customer_can"] = ["place a new order"]
    else:
        data["customer_cannot"] = ["change the shipping address", "change the quantity", "cancel the order"]
        data["customer_can"] = (
            ["start a return within 30 days of delivery", "ask for an exchange"] if order.status == "delivered"
            else [f"for a new address: {AFTER_SHIPPING_ADDRESS}", f"instead of cancelling: {AFTER_SHIPPING_CANCEL}"])
    return data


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
    except (NotFoundError, ConflictError, StoreUnavailableError) as e:
        return json.dumps({"error": str(e)})


def _product_id(product: str) -> str:
    """Accept a product ID (P-3001) or a name ('packing cubes')."""
    text = product.strip()
    if text.upper().startswith("P-"):
        return text.upper()
    match = catalog_service.find_product_in_text(text)
    if not match:
        names = ", ".join(p.name for p in catalog_service.list_products())
        raise NotFoundError(f"No product matches '{product}'. Available: {names}")
    return match.product_id


def _customer_email() -> str:
    return get_settings().default_customer_email


# ---- Order Agent: orders (.xlsx) ------------------------------------------------------------

def get_order(order_id: str) -> str:
    """Get one order with its status, ETA, shipping address and timeline. order_id looks like NV558721."""
    return _run(lambda: orders_service.get_order(order_id))


def list_my_orders() -> str:
    """List the signed-in customer's orders, newest first."""
    return _run(lambda: orders_service.list_orders(_customer_email()))


def place_order(product: str, quantity: int = 1, shipping_address: str | None = None) -> str:
    """Place a new order for a product (product ID like P-3001, or its name). Only when the customer clearly asks to buy."""
    return _run(lambda: orders_service.create_order(OrderCreate(
        product_id=_product_id(product), quantity=quantity,
        customer_email=_customer_email(), shipping_address=shipping_address)))


def update_shipping_address(order_id: str, address: str) -> str:
    """Change the shipping address of an order. Only possible before the order ships."""
    return _run(lambda: orders_service.update_order(order_id, OrderUpdate(shipping_address=address)))


def cancel_order(order_id: str) -> str:
    """Cancel an order. Only possible before it ships; after that the customer must start a return."""
    return _run(lambda: orders_service.cancel_order(order_id))


# ---- Order Agent: cart (append) -------------------------------------------------------------

def view_cart() -> str:
    """Show the cart: items (with item_id), quantities and subtotal."""
    return _run(cart_service.get_cart)


def list_products() -> str:
    """List the products in the catalog with their IDs and prices."""
    return _run(catalog_service.list_products)


def add_to_cart(product: str, quantity: int = 1) -> str:
    """Add a product to the cart (product ID like P-3001, or its name such as 'power bank'). Returns the updated cart."""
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


# ---- Support Agent: FAQ documents + Gmail escalation ----------------------------------------

def search_faqs(query: str) -> str:
    """Search the store's FAQ documents (orders, shipping, returns, payments, cart, account). Returns the best matches."""
    return _run(lambda: faq_service.search_faqs(query, limit=3))


def show_escalation_form(order_id: str | None = None, reason: str | None = None) -> str:
    """Show the customer a pre-filled form to contact a human agent (sent to support by Gmail).
    Use this when the customer wants a person, is unhappy, or the FAQs can't solve the problem."""
    return json.dumps({
        "escalation_form": True, "order_id": order_id, "reason": reason,
        "status": "Form shown to the customer under your reply. Nothing has been sent yet: the customer reviews "
                  "it and presses Send. The support team then replies by email within 24 hours.",
    })


def escalate_to_human(subject: str, message: str, order_id: str | None = None) -> str:
    """Send the case to the human support team by email right away, on behalf of the signed-in customer.
    Use only when the customer explicitly asks you to send it now; otherwise use show_escalation_form."""
    s = get_settings()
    return _run(lambda: escalation_service.create_escalation(EscalationRequest(
        name=s.default_customer_name, email=s.default_customer_email,
        subject=subject, message=message, order_id=order_id)))


ORDER_TOOLS = [get_order, list_my_orders, place_order, update_shipping_address, cancel_order,
               view_cart, list_products, add_to_cart, set_cart_quantity, remove_from_cart]
SUPPORT_TOOLS = [search_faqs, show_escalation_form, escalate_to_human]

# Which data source each tool uses (shown in the UI's "Behind the reply" trace).
TOOL_SOURCE = {
    **{f.__name__: "orders_xlsx" for f in (get_order, list_my_orders, place_order, update_shipping_address, cancel_order)},
    **{f.__name__: "cart" for f in (view_cart, list_products, add_to_cart, set_cart_quantity, remove_from_cart)},
    "search_faqs": "faq_docs",
    "show_escalation_form": "gmail_escalation",
    "escalate_to_human": "gmail_escalation",
}
