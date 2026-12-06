def test_list_orders_newest_first(client):
    orders = client.get("/api/orders", params={"email": "alex@example.com"}).json()
    assert [o["order_id"] for o in orders] == ["NV549870", "NV558721", "NV553104"]
    assert client.get("/api/orders", params={"email": "nobody@example.com"}).json() == []


def test_get_order_with_timeline(client):
    o = client.get("/api/orders/nv558721").json()  # case-insensitive id
    assert o["order_id"] == "NV558721"
    assert o["status"] == "out_for_delivery"
    assert [e["status"] for e in o["timeline"]] == ["placed", "processing", "out_for_delivery", "delivered"]
    assert o["timeline"][-1]["estimated"] is True


def test_get_missing_order_404(client):
    r = client.get("/api/orders/NV000000")
    assert r.status_code == 404
    assert r.json()["detail"] == "Order NV000000 not found"


def test_create_order(client):
    r = client.post("/api/orders", json={"product_id": "P-3002", "quantity": 2, "shipping_address": "1 Main St"})
    assert r.status_code == 201
    o = r.json()
    assert o["order_id"].startswith("NV") and len(o["order_id"]) == 8
    assert o["total"] == 79.98 and o["status"] == "placed"
    assert o["customer_email"] == "alex@example.com"
    assert client.get(f"/api/orders/{o['order_id']}").status_code == 200


def test_create_order_unknown_product(client):
    assert client.post("/api/orders", json={"product_id": "P-9999"}).status_code == 404


def test_update_status_adds_event(client):
    o = client.put("/api/orders/NV549870", json={"status": "shipped"}).json()
    assert o["status"] == "shipped"
    shipped = next(e for e in o["timeline"] if e["status"] == "shipped")
    assert shipped["at"] is not None


def test_update_quantity_and_address_before_shipping(client):
    o = client.put("/api/orders/NV549870", json={"quantity": 2, "shipping_address": "New address"}).json()
    assert o["quantity"] == 2 and o["total"] == 179.98
    assert o["shipping_address"] == "New address"


def test_update_address_after_shipping_409(client):
    r = client.put("/api/orders/NV558721", json={"shipping_address": "Too late"})
    assert r.status_code == 409


def test_deliver_clears_eta(client):
    o = client.put("/api/orders/NV558721", json={"status": "delivered"}).json()
    assert o["eta"] is None
    delivered = next(e for e in o["timeline"] if e["status"] == "delivered")
    assert delivered["estimated"] is False


def test_cancel_before_shipping(client):
    o = client.delete("/api/orders/NV549870").json()
    assert o["status"] == "cancelled" and o["eta"] is None
    assert [e["status"] for e in o["timeline"]] == ["placed", "processing", "cancelled"]
    assert client.put("/api/orders/NV549870", json={"status": "processing"}).status_code == 409


def test_cancel_after_shipping_409(client):
    assert client.delete("/api/orders/NV558721").status_code == 409


def test_hard_delete(client):
    assert client.delete("/api/orders/NV553104", params={"hard": True}).json()["order_id"] == "NV553104"
    assert client.get("/api/orders/NV553104").status_code == 404
