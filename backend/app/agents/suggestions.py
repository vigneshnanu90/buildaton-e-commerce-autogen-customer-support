"""Follow-up chips shown under a reply about one order: only things the customer can really do
at that order's status (no "Return this item" for a parcel that hasn't arrived yet)."""

from app.schemas.orders import Order


def order_suggestions(order: Order) -> list[str]:
    if order.status in ("placed", "processing"):
        return ["Change my address", "Cancel this order", "Talk to a human"]
    if order.status in ("shipped", "out_for_delivery"):
        return ["When will it arrive?", "What's the tracking number?", "Talk to a human"]
    if order.status == "delivered":
        if order.payment_status == "refunded":
            return ["Show my orders", "Talk to a human"]
        return ["Return this item", "Exchange it", "Talk to a human"]
    return ["Show my orders", "Talk to a human"]  # cancelled
