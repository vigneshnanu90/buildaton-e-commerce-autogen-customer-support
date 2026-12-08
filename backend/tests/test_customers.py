"""The customer profiles live in customers.xlsx, and customer actions are saved to the workbooks.

Every check reads the .xlsx file itself with openpyxl, so it proves what is in Excel, not just what
the API returns.
"""

from openpyxl import load_workbook

from app.config import get_settings
from app.storage.stores import customers_store


def sheet_rows(path, sheet: str) -> list[dict]:
    wb = load_workbook(path, read_only=True)
    try:  # close it: an open read-only workbook blocks the app's atomic save on Windows
        rows = list(wb[sheet].iter_rows(values_only=True))
    finally:
        wb.close()
    return [dict(zip(rows[0], r, strict=False)) for r in rows[1:] if any(v is not None for v in r)]


def customers() -> dict[str, dict]:
    return {r["user_id"]: r for r in sheet_rows(get_settings().customers_path, "customers")}


def as_user(user_id: str) -> dict:
    return {"X-User-Id": user_id}


# ---- profiles ---------------------------------------------------------------------------------------

def test_the_ten_profiles_are_seeded_into_excel(client):
    rows = customers()
    assert sorted(rows) == [f"u{n:02d}" for n in range(1, 11)]
    assert rows["u02"]["name"] == "Priya Sharma" and rows["u02"]["email"] == "priya@example.com"
    assert rows["u02"]["created_at"]


def test_the_api_lists_the_profiles_from_excel(client):
    users = client.get("/api/users").json()
    assert [u["user_id"] for u in users] == list(customers())
    assert client.get("/api/users/me", headers=as_user("u03")).json()["name"] == "Marcus Lee"


def test_profile_changes_are_saved_to_excel(client):
    r = client.patch("/api/users/me", headers=as_user("u04"),
                     json={"name": "Sofia R. Rossi", "address": "Via Torino 5, Milan"})
    assert r.status_code == 200 and r.json()["address"] == "Via Torino 5, Milan"
    row = customers()["u04"]
    assert (row["name"], row["address"], row["city"]) == ("Sofia R. Rossi", "Via Torino 5, Milan", "Milan")
    assert row["updated_at"] >= row["created_at"]
    assert customers()["u05"]["name"] == "Daniel Okafor"  # nobody else changes
    assert client.get("/api/users/me", headers=as_user("u04")).json()["name"] == "Sofia R. Rossi"


def test_the_email_and_unknown_fields_cant_be_changed(client):
    assert client.patch("/api/users/me", json={"email": "someone@else.com"}).status_code == 422
    assert client.patch("/api/users/me", json={"name": "  "}).status_code == 422
    assert customers()["u01"]["email"] == "alex@example.com"


def test_a_customer_added_in_excel_can_use_the_app(client):
    """The workbook is the source: a row typed into customers.xlsx is a working profile, no restart."""
    with customers_store().transaction() as tx:
        tx.table("customers").append({"user_id": "u11", "name": "Nora Park", "email": "nora@example.com",
                                      "city": "Seoul", "address": "1 Sejong-daero, Seoul", "avatar": "👩"})
    assert client.get("/api/users/me", headers=as_user("u11")).json()["name"] == "Nora Park"
    assert "u11" in [u["user_id"] for u in client.get("/api/users").json()]
    assert client.get("/api/cart", headers=as_user("u11")).json()["items"] == []
    assert client.get("/api/users/me", headers=as_user("u12")).status_code == 400  # not in the sheet


# ---- cart and orders --------------------------------------------------------------------------------

def test_adding_to_the_cart_adds_a_row_in_excel(client):
    before = [r for r in sheet_rows(get_settings().cart_path, "cart") if r["user_id"] == "u06"]
    cart = client.post("/api/cart/items", headers=as_user("u06"), json={"product_id": "P-3001", "quantity": 2}).json()
    item = next(i for i in cart["items"] if i["product_id"] == "P-3001")
    rows = [r for r in sheet_rows(get_settings().cart_path, "cart") if r["user_id"] == "u06"]
    assert len(rows) == len(before) + 1
    row = next(r for r in rows if r["item_id"] == item["item_id"])
    assert (row["product_id"], row["quantity"]) == ("P-3001", 2)
    log = sheet_rows(get_settings().cart_path, "cart_log")
    assert log[-1]["action"] == "add" and log[-1]["user_id"] == "u06"


def test_removing_from_the_cart_deletes_the_row_in_excel(client):
    cart = client.post("/api/cart/items", headers=as_user("u07"), json={"product_id": "P-3001"}).json()
    item_id = next(i["item_id"] for i in cart["items"] if i["product_id"] == "P-3001")
    client.delete(f"/api/cart/items/{item_id}", headers=as_user("u07"))
    assert item_id not in {r["item_id"] for r in sheet_rows(get_settings().cart_path, "cart")}
    assert sheet_rows(get_settings().cart_path, "cart_log")[-1]["action"] == "remove"


def test_removing_an_order_deletes_its_rows_in_excel(client):
    """What the Order Agent's delete_order tool does when a customer asks to remove an order."""
    from app.agents.tools import delete_order
    from app.users import get_profile, use_user

    order_id = client.get("/api/orders", headers=as_user("u08")).json()[0]["order_id"]
    profile = get_profile("u08")
    assert profile is not None
    with use_user(profile):
        assert '"deleted": true' in delete_order(order_id)
    path = get_settings().orders_path
    assert order_id not in {r["order_id"] for r in sheet_rows(path, "orders")}
    assert order_id not in {r["order_id"] for r in sheet_rows(path, "order_events")}


def test_hard_delete_through_the_api_removes_the_rows_too(client):
    order_id = client.get("/api/orders", headers=as_user("u09")).json()[0]["order_id"]
    assert client.delete(f"/api/orders/{order_id}?hard=true", headers=as_user("u09")).status_code == 200
    assert order_id not in {r["order_id"] for r in sheet_rows(get_settings().orders_path, "orders")}


def test_cancelling_keeps_the_order_row_marked_cancelled(client):
    orders = client.get("/api/orders", headers=as_user("u01")).json()
    order_id = next(o["order_id"] for o in orders if o["status"] in ("placed", "processing"))
    client.delete(f"/api/orders/{order_id}", headers=as_user("u01"))  # default: cancel, not delete
    row = next(r for r in sheet_rows(get_settings().orders_path, "orders") if r["order_id"] == order_id)
    assert row["status"] == "cancelled"
