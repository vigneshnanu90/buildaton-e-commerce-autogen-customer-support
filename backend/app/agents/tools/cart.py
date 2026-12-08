"""Order Agent tools: the shopping cart (rows appended to cart.xlsx) and the product catalog."""

from app.errors import NotFoundError
from app.services import cart_service, catalog_service

from .common import _product_id, _run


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
