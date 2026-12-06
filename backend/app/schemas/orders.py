from typing import Literal

from pydantic import BaseModel, Field

OrderStatus = Literal["placed", "processing", "shipped", "out_for_delivery", "delivered", "cancelled"]

# Order of the steps on the timeline, and the label shown for each.
STATUS_RANK: dict[str, int] = {
    "placed": 0, "processing": 1, "shipped": 2, "out_for_delivery": 3, "delivered": 4, "cancelled": 5,
}
STATUS_LABEL: dict[str, str] = {
    "placed": "Order placed",
    "processing": "Processed",
    "shipped": "Shipped",
    "out_for_delivery": "Out for delivery",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
}
# Once an order reaches one of these it can no longer be changed or cancelled.
SHIPPED_STATUSES = {"shipped", "out_for_delivery", "delivered"}


class OrderEvent(BaseModel):
    status: OrderStatus
    label: str
    at: str | None = Field(None, description="ISO time; null = not reached yet")
    estimated: bool = False


class Order(BaseModel):
    order_id: str = Field(examples=["NV558721"])
    customer_email: str
    product_id: str | None = None
    product_name: str
    product_image: str
    quantity: int
    total: float
    currency: str
    ordered_at: str
    status: OrderStatus
    eta: str | None = None
    shipping_address: str | None = None
    timeline: list[OrderEvent]


class OrderCreate(BaseModel):
    product_id: str = Field(examples=["P-3001"])
    quantity: int = Field(1, ge=1, le=99)
    customer_email: str | None = Field(None, description="Defaults to the demo customer")
    shipping_address: str | None = None


class OrderUpdate(BaseModel):
    """Send only the fields to change. Quantity and address can change only before the order ships."""

    status: OrderStatus | None = None
    eta: str | None = None
    quantity: int | None = Field(None, ge=1, le=99)
    shipping_address: str | None = None
