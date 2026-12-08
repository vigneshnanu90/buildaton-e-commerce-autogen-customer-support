from pydantic import BaseModel, Field, computed_field


class Product(BaseModel):
    product_id: str
    name: str
    image: str
    price: float
    category: str | None = None
    description: str | None = None
    brand: str | None = None
    product_type: str | None = None  # e.g. "headphones": substitutes are the same type from another brand
    stock: int | None = None         # units available; 0 = out of stock (None = not tracked)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def in_stock(self) -> bool:
        return self.stock is None or self.stock > 0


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
