"""Cart queries (cart.xlsx). Each test profile has its own cart: rows carry the user_id, and every
function works on the current user's rows only (app/users.py). Rows from before profiles existed (no
user_id) belong to the default profile.

Adding a product that is not in the cart APPENDS a new row to the `cart` sheet.
Every change (add / update / remove / clear) also appends a row to `cart_log`.
"""

from app.config import get_settings
from app.errors import NotFoundError
from app.schemas.cart import Cart, CartItem
from app.services import catalog_service
from app.storage.stores import cart_store
from app.storage.xlsx_store import Row, Transaction
from app.users import current_user, default_profile
from app.utils import now_iso, short_id


def _owner(row: Row) -> str:
    return row.get("user_id") or default_profile().user_id


def _rows(tx: Transaction) -> list[Row]:
    uid = current_user().user_id
    return [r for r in tx.table("cart").all() if _owner(r) == uid]


def _row(tx: Transaction, item_id: str) -> Row:
    row = next((r for r in _rows(tx) if r["item_id"] == item_id), None)
    if not row:  # another user's item is "not found" too
        raise NotFoundError(f"Cart item {item_id} not found")
    return row


def _build(tx: Transaction) -> Cart:
    items = [CartItem(**r) for r in _rows(tx)]
    subtotal = round(sum(i.price * i.quantity for i in items), 2)
    return Cart(items=items, subtotal=subtotal, currency=get_settings().currency)


def _log(tx: Transaction, action: str, item_id: str | None, product_id: str | None, quantity: int | None) -> None:
    tx.table("cart_log").append({
        "at": now_iso(), "action": action, "item_id": item_id, "product_id": product_id,
        "quantity": quantity, "subtotal": _build(tx).subtotal, "user_id": current_user().user_id,
    })


def get_cart() -> Cart:
    with cart_store().transaction() as tx:
        return _build(tx)


def add_item(product_id: str, quantity: int = 1) -> Cart:
    """Append a product to the cart, or raise its quantity if it is already there.
    Out-of-stock products raise OutOfStockError with substitutes from other brands."""
    product = catalog_service.get_product(product_id)  # raises NotFoundError
    catalog_service.ensure_available(product)
    with cart_store().transaction() as tx:
        cart = tx.table("cart")
        existing = next((r for r in _rows(tx) if r["product_id"] == product.product_id), None)
        if existing:
            item_id = existing["item_id"]
            cart.update({"item_id": item_id}, {"quantity": int(existing["quantity"]) + quantity, "updated_at": now_iso()})
        else:
            item_id = short_id("ci_")
            cart.append({
                "item_id": item_id, "product_id": product.product_id, "name": product.name, "image": product.image,
                "price": product.price, "quantity": quantity, "added_at": now_iso(), "updated_at": now_iso(),
                "user_id": current_user().user_id,
            })
        _log(tx, "add", item_id, product.product_id, quantity)
        return _build(tx)


def set_quantity(item_id: str, quantity: int) -> Cart:
    """Set an item's quantity; 0 removes it."""
    if quantity <= 0:
        return remove_item(item_id)
    with cart_store().transaction() as tx:
        row = _row(tx, item_id)
        tx.table("cart").update({"item_id": item_id}, {"quantity": quantity, "updated_at": now_iso()})
        _log(tx, "update", item_id, row["product_id"], quantity)
        return _build(tx)


def remove_item(item_id: str) -> Cart:
    with cart_store().transaction() as tx:
        row = _row(tx, item_id)
        tx.table("cart").delete({"item_id": item_id})
        _log(tx, "remove", item_id, row["product_id"], 0)
        return _build(tx)


def clear_cart() -> Cart:
    with cart_store().transaction() as tx:
        mine = _rows(tx)
        for r in mine:
            tx.table("cart").delete({"item_id": r["item_id"]})
        if mine:
            _log(tx, "clear", None, None, 0)
        return _build(tx)
