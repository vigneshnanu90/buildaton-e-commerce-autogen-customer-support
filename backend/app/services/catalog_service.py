"""Product catalog (the `catalog` sheet of orders.xlsx): 200 products, each with a brand, a product type
and stock. Out-of-stock products can't be added to the cart or ordered; `find_substitutes` suggests the
same kind of product from other brands that is in stock, closest in price first."""

import re

from app.errors import NotFoundError, OutOfStockError
from app.schemas.cart import Product
from app.storage.stores import orders_store
from app.utils import money

# Words that say nothing about which product is meant.
_GENERIC = {"set", "pack", "for", "the", "with", "and"}
_WORD = re.compile(r"[a-z0-9-]+")
_STOP = _GENERIC | {"a", "an", "my", "to", "of", "in", "me", "some", "any", "do", "you", "have", "show", "find",
                    "add", "cart", "buy", "want", "need", "looking", "please", "products", "product", "items"}


def _product(row: dict) -> Product:
    stock = row.get("stock")
    return Product(**{**row, "stock": int(stock) if stock is not None else None})


def list_products() -> list[Product]:
    with orders_store().transaction() as tx:
        return [_product(r) for r in tx.table("catalog").all()]


def get_product(product_id: str) -> Product:
    with orders_store().transaction() as tx:
        row = tx.table("catalog").first(product_id=product_id.strip().upper())
    if not row:
        raise NotFoundError(f"Product {product_id} not found")
    return _product(row)


def search_products(query: str = "", category: str | None = None, in_stock: bool | None = None,
                    limit: int | None = None) -> list[Product]:
    """Products whose name, brand, type, category or description contain the query's words (best match
    first; plural/singular forgiven), optionally filtered by category and availability."""
    products = list_products()
    if category:
        products = [p for p in products if (p.category or "").lower() == category.strip().lower()]
    if in_stock is not None:
        products = [p for p in products if p.in_stock == in_stock]
    words = [w.rstrip("s") for w in _WORD.findall(query.lower()) if w not in _STOP and len(w) > 1]
    if words:
        def score(p: Product) -> int:
            hay = " ".join(str(x or "") for x in (p.name, p.brand, p.product_type, p.category)).lower().replace("_", " ")
            desc = (p.description or "").lower()
            hay_words = {w.rstrip("s") for w in _WORD.findall(hay)}
            return sum(3 if w in hay_words else 1 if w in desc else 0 for w in words)
        scored = [(score(p), i, p) for i, p in enumerate(products)]
        products = [p for s, _, p in sorted(scored, key=lambda x: (-x[0], x[1])) if s > 0]
    return products[:limit] if limit else products


def find_product_in_text(text: str) -> Product | None:
    """Best catalog match for free text such as 'add a power bank to my cart'. On a tie the original
    demo products (listed first) win, then in-stock ones."""
    words = set(_WORD.findall(text.lower()))
    best, best_score = None, (0, False)
    for p in list_products():
        if p.name.lower() in text.lower():
            return p
        name_words = {w for w in _WORD.findall(p.name.lower()) if len(w) > 2 and w not in _GENERIC}
        score = (len(name_words & words), p.in_stock)
        if score[0] and score > best_score:
            best, best_score = p, score
    return best


def find_substitutes(product_id: str, limit: int = 3) -> list[Product]:
    """In-stock products of the same type from other brands, closest in price first (falls back to the
    same category when no other brand makes that type)."""
    product = get_product(product_id)
    pool = [p for p in list_products()
            if p.product_id != product.product_id and p.in_stock and p.brand != product.brand]
    same_type = [p for p in pool if product.product_type and p.product_type == product.product_type]
    candidates = same_type or [p for p in pool if p.category == product.category]
    return sorted(candidates, key=lambda p: (abs(p.price - product.price), p.product_id))[:limit]


def ensure_available(product: Product) -> None:
    """Raise OutOfStockError (with substitutes) when the product can't be sold right now."""
    if product.in_stock:
        return
    subs = find_substitutes(product.product_id)
    alternatives = "; ".join(f"{p.name} ({p.product_id}, {money(p.price)})" for p in subs)
    raise OutOfStockError(
        f"{product.name} ({product.product_id}) is out of stock."
        + (f" In-stock alternatives from other brands: {alternatives}." if subs else ""),
        {"product": product.model_dump(), "substitutes": [p.model_dump() for p in subs]},
    )
