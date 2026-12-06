from pydantic import BaseModel, Field


class Product(BaseModel):
    product_id: str
    name: str
    image: str
    price: float
    category: str | None = None
    description: str | None = None


class CartItem(BaseModel):
    item_id: str
    product_id: str
    name: str
    image: str
    price: float
    quantity: int


class Cart(BaseModel):
    items: list[CartItem]
    subtotal: float
    currency: str


class CartItemCreate(BaseModel):
    product_id: str = Field(examples=["P-3001"])
    quantity: int = Field(1, ge=1, le=99)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=0, le=99, description="0 removes the item")
