"""Sample data written into the xlsx workbooks and Markdown FAQ documents: a 15-product catalog and
16 orders for the demo customer, covering every order status and payment status. The first three
orders and the cart match the UI's mock mode (frontend/src/lib/mock-data.ts)."""

from datetime import datetime, timedelta

from app.config import Settings, get_settings
from app.faq_seed import FAQ_DOCS
from app.schemas.orders import STATUS_LABEL, STATUS_RANK
from app.storage.stores import cart_store, escalations_store, orders_store

EMAIL = "alex@example.com"
HOME = "221B Baker Street, London"

CATALOG = [
    {"product_id": "P-1001", "name": "Travel Backpack", "image": "🎒", "price": 79.99, "category": "Bags",
     "description": "30 L water-resistant backpack with a padded 16-inch laptop sleeve and a luggage strap."},
    {"product_id": "P-1002", "name": "Wireless Headphones", "image": "🎧", "price": 129.99, "category": "Electronics",
     "description": "Over-ear Bluetooth 5.3 headphones with active noise cancelling and 35-hour battery life."},
    {"product_id": "P-1003", "name": "Running Sneakers", "image": "👟", "price": 89.99, "category": "Footwear",
     "description": "Lightweight running shoes with a breathable mesh upper and cushioned foam sole."},
    {"product_id": "P-1004", "name": "Smart Fitness Watch", "image": "⌚", "price": 149.99, "category": "Electronics",
     "description": "Fitness watch with heart-rate monitor, built-in GPS, sleep tracking and 7-day battery."},
    {"product_id": "P-1005", "name": "Bluetooth Speaker", "image": "🔊", "price": 59.99, "category": "Electronics",
     "description": "Portable waterproof (IPX7) speaker with 360° sound and 12-hour battery."},
    {"product_id": "P-1006", "name": "Denim Jacket", "image": "🧥", "price": 69.99, "category": "Clothing",
     "description": "Classic mid-wash denim jacket made from organic cotton."},
    {"product_id": "P-1007", "name": "Polarized Sunglasses", "image": "🕶️", "price": 45.0, "category": "Accessories",
     "description": "Polarized UV400 sunglasses with a lightweight frame and protective case."},
    {"product_id": "P-1008", "name": "Yoga Mat", "image": "🧘", "price": 34.99, "category": "Fitness",
     "description": "6 mm non-slip yoga mat with alignment lines and a carry strap."},
    {"product_id": "P-1009", "name": "Ceramic Mug Set", "image": "☕", "price": 27.5, "category": "Home",
     "description": "Set of 4 stoneware mugs, 350 ml each, microwave and dishwasher safe."},
    {"product_id": "P-1010", "name": "Mechanical Keyboard", "image": "⌨️", "price": 99.0, "category": "Electronics",
     "description": "Compact 75% wireless mechanical keyboard with hot-swappable switches and RGB backlight."},
    {"product_id": "P-1021", "name": "Insulated Water Bottle", "image": "🧴", "price": 24.5, "category": "Outdoors",
     "description": "750 ml stainless-steel bottle that keeps drinks cold for 24 h or hot for 12 h."},
    {"product_id": "P-2210", "name": "Merino Wool Socks (3-pack)", "image": "🧦", "price": 18.0, "category": "Clothing",
     "description": "Soft, odour-resistant merino wool hiking socks, 3 pairs."},
    {"product_id": "P-3001", "name": "Packing Cubes Set", "image": "🧳", "price": 29.0, "category": "Bags",
     "description": "Set of 4 zippered packing cubes in different sizes with mesh tops."},
    {"product_id": "P-3002", "name": "USB-C Power Bank", "image": "🔋", "price": 39.99, "category": "Electronics",
     "description": "10,000 mAh power bank with 20 W USB-C fast charging; allowed in airline carry-on bags."},
    {"product_id": "P-3003", "name": "Rain Cover for Backpack", "image": "☔", "price": 14.99, "category": "Bags",
     "description": "Waterproof stretch cover for 20-35 L backpacks that packs into its own pouch."},
]

ORDERS: list[dict] = []
ORDER_EVENTS: list[dict] = []


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _event(order_id, status, at, estimated=False):
    return {"order_id": order_id, "status": status, "label": STATUS_LABEL[status], "at": at, "estimated": estimated}


def _add(order_id, product_id, qty, ordered_at, status, *, eta=None, delivered_at=None, cancelled_at=None,
         payment=("Visa •••• 4242", "paid"), tracking=(None, None), address=HOME, events=None):
    """One order row plus its timeline. Unless `events` is given, the timeline is built from the status:
    steps already reached get times, the next ones stay open and delivery shows the ETA."""
    p = next(c for c in CATALOG if c["product_id"] == product_id)
    ORDERS.append({
        "order_id": order_id, "customer_email": EMAIL, "product_id": product_id, "product_name": p["name"],
        "product_image": p["image"], "product_description": p["description"], "quantity": qty,
        "unit_price": p["price"], "total": round(p["price"] * qty, 2), "currency": "USD", "ordered_at": ordered_at,
        "status": status, "eta": eta, "shipping_address": address, "payment_method": payment[0],
        "payment_status": payment[1], "carrier": tracking[0], "tracking_number": tracking[1],
        "updated_at": cancelled_at or delivered_at or ordered_at,
    })
    if events is not None:
        ORDER_EVENTS.extend(_event(order_id, *e) for e in events)
        return
    t = datetime.fromisoformat(ordered_at.replace("Z", ""))
    ORDER_EVENTS.append(_event(order_id, "placed", ordered_at))
    if status == "cancelled":
        ORDER_EVENTS.append(_event(order_id, "cancelled", cancelled_at))
        return
    rank = STATUS_RANK[status]
    end = datetime.fromisoformat((delivered_at or eta).replace("Z", ""))
    steps = {
        "processing": _iso(t + timedelta(minutes=25)),
        "shipped": _iso(t + timedelta(days=1, hours=2)),
        "out_for_delivery": _iso(end.replace(hour=8, minute=5)),
        "delivered": delivered_at,
    }
    for s in ("processing", "shipped", "out_for_delivery", "delivered"):
        if STATUS_RANK[s] <= rank:
            ORDER_EVENTS.append(_event(order_id, s, steps[s]))
        elif s == "delivered":
            ORDER_EVENTS.append(_event(order_id, s, eta, estimated=True))
        elif s == "shipped":
            ORDER_EVENTS.append(_event(order_id, s, None))


# The three orders the UI's mock mode also has (fixed timelines).
_add("NV558721", "P-1001", 1, "2026-12-02T17:02:00Z", "out_for_delivery", eta="2026-12-07T20:00:00Z",
     tracking=("UPS", "1Z999AA10123456784"), events=[
         ("placed", "2026-12-02T17:02:00Z"), ("processing", "2026-12-02T17:10:00Z"),
         ("out_for_delivery", "2026-12-06T08:17:00Z"), ("delivered", "2026-12-07T20:00:00Z", True)])
_add("NV553104", "P-1002", 1, "2026-11-25T10:14:00Z", "delivered", delivered_at="2026-11-28T15:40:00Z",
     tracking=("FedEx", "771234567890"), events=[
         ("placed", "2026-11-25T10:14:00Z"), ("processing", "2026-11-25T10:32:00Z"),
         ("shipped", "2026-11-26T09:00:00Z"), ("delivered", "2026-11-28T15:40:00Z")])
_add("NV549870", "P-1003", 1, "2026-12-05T13:20:00Z", "processing", eta="2026-12-10T20:00:00Z",
     payment=("PayPal", "paid"), events=[
         ("placed", "2026-12-05T13:20:00Z"), ("processing", "2026-12-05T14:02:00Z"),
         ("shipped", None), ("delivered", "2026-12-10T20:00:00Z", True)])

# More order history: every status and payment status.
_add("NV525617", "P-1010", 1, "2026-12-05T08:10:00Z", "placed", eta="2026-12-11T20:00:00Z",
     payment=("Cash on delivery", "pending"))
_add("NV522340", "P-3001", 1, "2026-12-04T22:40:00Z", "placed", eta="2026-12-10T20:00:00Z",
     payment=("Mastercard •••• 5521", "failed"))
_add("NV561230", "P-1004", 1, "2026-12-04T09:30:00Z", "shipped", eta="2026-12-08T20:00:00Z",
     payment=("Mastercard •••• 5521", "paid"), tracking=("DHL", "4930229107"))
_add("NV547812", "P-1005", 2, "2026-12-03T19:45:00Z", "shipped", eta="2026-12-09T20:00:00Z",
     payment=("Apple Pay", "paid"), tracking=("USPS", "9400111899223344556677"))
_add("NV509731", "P-1002", 1, "2026-12-03T12:00:00Z", "processing", eta="2026-12-09T20:00:00Z",
     payment=("Mastercard •••• 5521", "paid"), address="14 Market Lane, Manchester")
_add("NV542095", "P-1006", 1, "2026-12-01T11:05:00Z", "cancelled", cancelled_at="2026-12-01T15:30:00Z",
     payment=("Visa •••• 4242", "refunded"))
_add("NV512985", "P-3003", 1, "2026-11-30T10:00:00Z", "cancelled", cancelled_at="2026-11-30T10:45:00Z",
     payment=("PayPal", "refunded"))
_add("NV538764", "P-1007", 1, "2026-11-29T16:20:00Z", "delivered", delivered_at="2026-12-02T13:05:00Z",
     payment=("PayPal", "paid"), tracking=("UPS", "1Z999AA10198765432"))
_add("NV536201", "P-3002", 1, "2026-11-28T09:15:00Z", "delivered", delivered_at="2026-12-01T11:20:00Z",
     tracking=("UPS", "1Z999AA10155501234"))
_add("NV531458", "P-1008", 1, "2026-11-22T18:40:00Z", "delivered", delivered_at="2026-11-26T16:10:00Z",
     payment=("Mastercard •••• 5521", "refunded"), tracking=("DHL", "4930117722"))  # returned
_add("NV528903", "P-1009", 2, "2026-11-20T12:25:00Z", "delivered", delivered_at="2026-11-24T10:45:00Z",
     payment=("Cash on delivery", "paid"), tracking=("Royal Mail", "RM482913377GB"))
_add("NV519876", "P-1021", 2, "2026-11-18T08:50:00Z", "delivered", delivered_at="2026-11-21T14:30:00Z",
     payment=("Apple Pay", "paid"), tracking=("FedEx", "771298765432"))
_add("NV516402", "P-2210", 3, "2026-11-15T20:05:00Z", "delivered", delivered_at="2026-11-19T12:00:00Z",
     payment=("PayPal", "paid"), tracking=("USPS", "9400111899223300112233"))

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
