from fastapi import APIRouter, status

from app.schemas.cart import Cart, CartItemCreate, CartItemUpdate, Product
from app.services import cart_service, catalog_service

router = APIRouter(prefix="/api", tags=["Cart (Order Agent · append)"])


@router.get("/cart", response_model=Cart, summary="Current cart")
def get_cart():
    return cart_service.get_cart()


@router.post("/cart/items", response_model=Cart, status_code=status.HTTP_201_CREATED,
             summary="Add a product (appends a row to cart.xlsx)")
def add_item(body: CartItemCreate):
    return cart_service.add_item(body.product_id, body.quantity)


@router.put("/cart/items/{item_id}", response_model=Cart, summary="Set an item's quantity (0 removes it)")
def update_item(item_id: str, body: CartItemUpdate):
    return cart_service.set_quantity(item_id, body.quantity)


@router.delete("/cart/items/{item_id}", response_model=Cart, summary="Remove an item")
def remove_item(item_id: str):
    return cart_service.remove_item(item_id)


@router.delete("/cart", response_model=Cart, summary="Empty the cart")
def clear_cart():
    return cart_service.clear_cart()


@router.get("/catalog", response_model=list[Product], tags=["Catalog"], summary="Products that can be added")
def list_products():
    return catalog_service.list_products()
