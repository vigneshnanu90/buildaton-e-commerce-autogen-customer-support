"""Product catalog (the `catalog` sheet of orders.xlsx)."""

import re

from app.errors import NotFoundError
from app.schemas.cart import Product
from app.storage.stores import orders_store

# Words that say nothing about which product is meant.
_GENERIC = {"set", "pack", "for", "the", "with", "and"}


def list_products() -> list[Product]:
    with orders_store().transaction() as tx:
        return [Product(**r) for r in tx.table("catalog").all()]


def get_product(product_id: str) -> Product:
    with orders_store().transaction() as tx:
        row = tx.table("catalog").first(product_id=product_id.strip().upper())
    if not row:
        raise NotFoundError(f"Product {product_id} not found")
    return Product(**row)


def find_product_in_text(text: str) -> Product | None:
    """Best catalog match for free text such as 'add a power bank to my cart'."""
    words = set(re.findall(r"[a-z0-9-]+", text.lower()))
    best, best_score = None, 0
    for p in list_products():
        if p.name.lower() in text.lower():
            return p
        name_words = {w for w in re.findall(r"[a-z0-9-]+", p.name.lower()) if len(w) > 2 and w not in _GENERIC}
        score = len(name_words & words)
        if score > best_score:
            best, best_score = p, score
    return best
