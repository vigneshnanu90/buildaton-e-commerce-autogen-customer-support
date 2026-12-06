"""Sample data: the same orders, cart, catalog and FAQs the UI's mock mode uses
(frontend/src/lib/mock-data.ts), written into xlsx workbooks and Markdown FAQ documents."""

from app.config import Settings, get_settings
from app.faq_seed import FAQ_DOCS
from app.schemas.orders import STATUS_LABEL
from app.storage.stores import cart_store, escalations_store, orders_store

EMAIL = "alex@example.com"

CATALOG = [
    {"product_id": "P-1001", "name": "Travel Backpack", "image": "🎒", "price": 79.99},
    {"product_id": "P-1002", "name": "Wireless Headphones", "image": "🎧", "price": 129.99},
    {"product_id": "P-1003", "name": "Running Sneakers", "image": "👟", "price": 89.99},
    {"product_id": "P-1021", "name": "Insulated Water Bottle", "image": "🧴", "price": 24.5},
    {"product_id": "P-2210", "name": "Merino Wool Socks (3-pack)", "image": "🧦", "price": 18.0},
    {"product_id": "P-3001", "name": "Packing Cubes Set", "image": "🧳", "price": 29.0},
    {"product_id": "P-3002", "name": "USB-C Power Bank", "image": "🔋", "price": 39.99},
    {"product_id": "P-3003", "name": "Rain Cover for Backpack", "image": "☔", "price": 14.99},
]


def _order(order_id, product_id, ordered_at, status, eta, address="221B Baker Street, London"):
    p = next(c for c in CATALOG if c["product_id"] == product_id)
    return {
        "order_id": order_id, "customer_email": EMAIL, "product_id": product_id, "product_name": p["name"],
        "product_image": p["image"], "quantity": 1, "unit_price": p["price"], "total": p["price"], "currency": "USD",
        "ordered_at": ordered_at, "status": status, "eta": eta, "shipping_address": address, "updated_at": ordered_at,
    }


def _event(order_id, status, at, estimated=False):
    return {"order_id": order_id, "status": status, "label": STATUS_LABEL[status], "at": at, "estimated": estimated}


ORDERS = [
    _order("NV558721", "P-1001", "2026-12-02T17:02:00Z", "out_for_delivery", "2026-12-07T20:00:00Z"),
    _order("NV553104", "P-1002", "2026-11-25T10:14:00Z", "delivered", None),
    _order("NV549870", "P-1003", "2026-12-05T13:20:00Z", "processing", "2026-12-10T20:00:00Z"),
]

ORDER_EVENTS = [
    _event("NV558721", "placed", "2026-12-02T17:02:00Z"),
    _event("NV558721", "processing", "2026-12-02T17:10:00Z"),
    _event("NV558721", "out_for_delivery", "2026-12-06T08:17:00Z"),
    _event("NV558721", "delivered", "2026-12-07T20:00:00Z", estimated=True),
    _event("NV553104", "placed", "2026-11-25T10:14:00Z"),
    _event("NV553104", "processing", "2026-11-25T10:32:00Z"),
    _event("NV553104", "shipped", "2026-11-26T09:00:00Z"),
    _event("NV553104", "delivered", "2026-11-28T15:40:00Z"),
    _event("NV549870", "placed", "2026-12-05T13:20:00Z"),
    _event("NV549870", "processing", "2026-12-05T14:02:00Z"),
    _event("NV549870", "shipped", None),
    _event("NV549870", "delivered", "2026-12-10T20:00:00Z", estimated=True),
]

CART = [
    {"item_id": "ci_1", "product_id": "P-1021", "name": "Insulated Water Bottle", "image": "🧴", "price": 24.5,
     "quantity": 1, "added_at": "2026-12-05T09:00:00Z", "updated_at": "2026-12-05T09:00:00Z"},
    {"item_id": "ci_2", "product_id": "P-2210", "name": "Merino Wool Socks (3-pack)", "image": "🧦", "price": 18.0,
     "quantity": 2, "added_at": "2026-12-05T09:05:00Z", "updated_at": "2026-12-05T09:05:00Z"},
]



def _write_faqs(settings: Settings, reset: bool) -> None:
    folder = settings.faqs_dir
    folder.mkdir(parents=True, exist_ok=True)
    for filename, (title, category, entries) in FAQ_DOCS.items():
        path = folder / filename
        if path.exists() and not reset:
            continue
        body = [f"# {title}", f"Category: {category}", ""]
        for q, a in entries:
            body += [f"## {q}", a, ""]
        path.write_text("\n".join(body), encoding="utf-8")
    if reset:  # forget answers learned from chat
        settings.learned_faqs_path.unlink(missing_ok=True)


def ensure_data(reset: bool = False) -> list[str]:
    """Create any missing data file with sample data (or rebuild all of them with reset=True).
    Returns the names of the files written."""
    settings = get_settings()
    written = []
    for store, seed in (
        (orders_store(), {"orders": ORDERS, "order_events": ORDER_EVENTS, "catalog": CATALOG}),
        (cart_store(), {"cart": CART}),
        (escalations_store(), {}),
    ):
        if reset or not store.exists():
            store.create(seed)
            written.append(store.path.name)
    missing = [f for f in FAQ_DOCS if not (settings.faqs_dir / f).exists()]
    if reset or missing:
        _write_faqs(settings, reset)  # without reset, only missing documents are written
        written.append("faqs/")
    return written
