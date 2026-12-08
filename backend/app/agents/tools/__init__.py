"""Tools the agents can call. Each one is a thin wrapper over a service in app/services.

app/agents/crew turns them into CrewAI tools, which build the tool schema from the function
name, type hints and docstring, so the docstrings are written for the model. Every tool returns a
JSON string: the data on success, or {"error": "..."} that the agent can explain to the customer.

    common.py   JSON results, the order view, for_model (trimmed results for the model)
    orders.py   Order Agent: orders workbook
    cart.py     Order Agent: cart and catalog
    support.py  Support Agent: FAQ RAG and Gmail escalation
"""

from collections.abc import Callable

from .cart import add_to_cart, find_substitutes, list_products, remove_from_cart, set_cart_quantity, view_cart
from .common import CONVERSATION, for_model
from .orders import cancel_order, delete_order, find_orders, get_order, list_my_orders, place_order, update_shipping_address
from .support import escalate_to_human, record_answer, search_faqs, show_escalation_form

ORDER_TOOLS: list[Callable[..., str]] = [
    get_order, list_my_orders, find_orders, place_order, update_shipping_address, cancel_order, delete_order,
    view_cart, list_products, find_substitutes, add_to_cart, set_cart_quantity, remove_from_cart]
SUPPORT_TOOLS: list[Callable[..., str]] = [search_faqs, record_answer, show_escalation_form, escalate_to_human]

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

__all__ = [
    "CONVERSATION", "ORDER_TOOLS", "SUPPORT_TOOLS", "TOOL_SOURCE", "for_model",
    "get_order", "list_my_orders", "find_orders", "place_order", "update_shipping_address", "cancel_order",
    "delete_order", "view_cart", "list_products", "find_substitutes", "add_to_cart", "set_cart_quantity",
    "remove_from_cart", "search_faqs", "record_answer", "show_escalation_form", "escalate_to_human",
]
