"""Order queries (orders.xlsx: `orders` + `order_events` sheets)."""

from datetime import timedelta

from app.config import get_settings
from app.errors import ConflictError, NotFoundError
from app.schemas.orders import (
    SHIPPED_STATUSES, STATUS_LABEL, STATUS_RANK, Order, OrderCreate, OrderEvent, OrderUpdate,
)
from app.services.catalog_service import get_product
from app.storage.stores import orders_store
from app.storage.xlsx_store import Row, Transaction
from app.utils import digits, now_iso

_ORDER_FIELDS = set(Order.model_fields) - {"timeline"}

# What the customer can do instead once an order has shipped (same wording as the FAQ documents).
AFTER_SHIPPING_CANCEL = "You can refuse the delivery, or start a return within 30 days of delivery."
AFTER_SHIPPING_ADDRESS = "Contact support and we'll try to reroute it with the carrier."


def _timeline(events: list[Row]) -> list[OrderEvent]:
    items = [OrderEvent(**{**e, "estimated": bool(e.get("estimated"))}) for e in events]
    return sorted(items, key=lambda e: STATUS_RANK[e.status])


def _build(row: Row, events: list[Row]) -> Order:
    return Order(**{k: v for k, v in row.items() if k in _ORDER_FIELDS}, timeline=_timeline(events))


def _load(tx: Transaction, order_id: str) -> Order:
    order_id = order_id.strip().upper()
    row = tx.table("orders").first(order_id=order_id)
    if not row:
        raise NotFoundError(f"Order {order_id} not found")
    return _build(row, tx.table("order_events").find(order_id=order_id))


def _apply_status(tx: Transaction, order: Order, status: str) -> None:
    """Move an order to a new status and record it on the timeline."""
    if status == order.status:
        return
    events = tx.table("order_events")
    now = now_iso()
    changes: Row = {"status": status, "updated_at": now}

    if status == "cancelled":
        # Drop steps that never happened, then add the cancellation.
        for e in events.find(order_id=order.order_id):
            if e.get("at") is None or e.get("estimated"):
                events.delete({"order_id": order.order_id, "status": e["status"]})
        changes["eta"] = None
    elif status == "delivered":
        changes["eta"] = None

    if events.first(order_id=order.order_id, status=status):
        events.update({"order_id": order.order_id, "status": status}, {"at": now, "estimated": False})
    else:
        events.append({"order_id": order.order_id, "status": status, "label": STATUS_LABEL[status], "at": now, "estimated": False})
    tx.table("orders").update({"order_id": order.order_id}, changes)


# ---- queries -------------------------------------------------------------------------------

def list_orders(email: str | None = None) -> list[Order]:
    with orders_store().transaction() as tx:
        rows = tx.table("orders").all()
        events = tx.table("order_events").all()
    if email:
        rows = [r for r in rows if str(r.get("customer_email", "")).lower() == email.strip().lower()]
    orders = [_build(r, [e for e in events if e["order_id"] == r["order_id"]]) for r in rows]
    return sorted(orders, key=lambda o: o.ordered_at, reverse=True)


def get_order(order_id: str) -> Order:
    with orders_store().transaction() as tx:
        return _load(tx, order_id)


def find_active_order(email: str | None = None) -> Order | None:
    """The order a customer most likely means by 'my order': the one furthest along that isn't finished."""
    active = [o for o in list_orders(email) if o.status not in ("delivered", "cancelled")]
    return max(active, key=lambda o: STATUS_RANK[o.status], default=None)


# ---- commands ------------------------------------------------------------------------------

def create_order(data: OrderCreate) -> Order:
    product = get_product(data.product_id)  # raises NotFoundError
    settings = get_settings()
    with orders_store().transaction() as tx:
        orders = tx.table("orders")
        order_id = "NV" + digits(6)
        while orders.first(order_id=order_id):
            order_id = "NV" + digits(6)
        now, eta = now_iso(), now_iso(timedelta(days=5))
        orders.append({
            "order_id": order_id,
            "customer_email": (data.customer_email or settings.default_customer_email).lower(),
            "product_id": product.product_id, "product_name": product.name, "product_image": product.image,
            "quantity": data.quantity, "unit_price": product.price, "total": round(product.price * data.quantity, 2),
            "currency": settings.currency, "ordered_at": now, "status": "placed", "eta": eta,
            "shipping_address": data.shipping_address, "updated_at": now,
        })
        events = tx.table("order_events")
        events.append({"order_id": order_id, "status": "placed", "label": STATUS_LABEL["placed"], "at": now, "estimated": False})
        events.append({"order_id": order_id, "status": "delivered", "label": STATUS_LABEL["delivered"], "at": eta, "estimated": True})
        return _load(tx, order_id)


def update_order(order_id: str, data: OrderUpdate) -> Order:
    fields = data.model_dump(exclude_unset=True)
    with orders_store().transaction() as tx:
        order = _load(tx, order_id)
        if order.status == "cancelled":
            raise ConflictError(f"Order {order.order_id} is cancelled and can't be changed")
        if ({"quantity", "shipping_address"} & fields.keys()) and order.status in SHIPPED_STATUSES:
            raise ConflictError(f"Order {order.order_id} has already shipped, so its quantity and address can't be "
                                f"changed. {AFTER_SHIPPING_ADDRESS}")
        if fields.get("status") == "cancelled" and order.status in SHIPPED_STATUSES:
            raise ConflictError(f"Order {order.order_id} has already shipped, so it can't be cancelled. "
                                f"{AFTER_SHIPPING_CANCEL}")

        changes: Row = {}
        if fields.get("quantity"):
            row = tx.table("orders").first(order_id=order.order_id) or {}
            unit = row.get("unit_price") or order.total / order.quantity
            changes.update(quantity=fields["quantity"], total=round(unit * fields["quantity"], 2))
        if "shipping_address" in fields:
            changes["shipping_address"] = fields["shipping_address"]
        if fields.get("eta"):
            changes["eta"] = fields["eta"]
            tx.table("order_events").update(
                {"order_id": order.order_id, "status": "delivered", "estimated": True}, {"at": fields["eta"]})
        if changes:
            changes["updated_at"] = now_iso()
            tx.table("orders").update({"order_id": order.order_id}, changes)
        if fields.get("status"):
            _apply_status(tx, _load(tx, order.order_id), fields["status"])
        return _load(tx, order.order_id)


def cancel_order(order_id: str) -> Order:
    with orders_store().transaction() as tx:
        order = _load(tx, order_id)
        if order.status == "cancelled":
            return order
        if order.status in SHIPPED_STATUSES:
            raise ConflictError(f"Order {order.order_id} has already shipped, so it can't be cancelled. "
                                f"{AFTER_SHIPPING_CANCEL}")
        _apply_status(tx, order, "cancelled")
        return _load(tx, order.order_id)


def delete_order(order_id: str) -> Order:
    """Remove the order and its timeline from the workbook. Returns what was deleted."""
    with orders_store().transaction() as tx:
        order = _load(tx, order_id)
        tx.table("orders").delete({"order_id": order.order_id})
        tx.table("order_events").delete({"order_id": order.order_id})
        return order
