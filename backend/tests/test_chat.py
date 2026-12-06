import pytest


def ask(client, message):
    r = client.post("/api/chat", json={"conversation_id": "c1", "message": message})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("message, agent, tool, intent", [
    ("Where is order NV558721?", "order", "orders_xlsx", "order_status"),
    ("Is my order on the way?", "order", "orders_xlsx", "order_status"),
    ("Show my cart", "order", "cart", "cart_view"),
    ("Add packing cubes to my cart", "order", "cart", "cart_add"),
    ("How do returns work?", "support", "faq_docs", "faq"),
    ("Talk to a human", "support", "gmail_escalation", "escalate"),
    ("hello", "managing", "router", "smalltalk"),
])
def test_routing(client, message, agent, tool, intent):
    res = ask(client, message)
    assert (res["agent"], res["tool"], res["intent"]) == (agent, tool, intent)


def test_order_reply_has_attachment(client):
    res = ask(client, "Where is order NV558721?")
    assert res["attachments"][0]["type"] == "order"
    assert res["attachments"][0]["order"]["order_id"] == "NV558721"


def test_my_order_picks_furthest_active(client):
    assert ask(client, "Is my order on the way?")["attachments"][0]["order"]["order_id"] == "NV558721"


def test_unknown_order(client):
    res = ask(client, "Where is order NV000000?")
    assert "couldn't find" in res["reply"] and res["attachments"] == []


def test_chat_add_writes_cart(client):
    res = ask(client, "Add a power bank to my cart")
    assert "USB-C Power Bank" in res["reply"]
    assert any(i["product_id"] == "P-3002" for i in client.get("/api/cart").json()["items"])


def test_chat_remove_from_cart(client):
    res = ask(client, "Remove the socks from my cart")
    assert res["intent"] == "cart_remove"
    assert all(i["product_id"] != "P-2210" for i in client.get("/api/cart").json()["items"])


def test_escalation_form_carries_order_id(client):
    res = ask(client, "I want to talk to a human about NV549870")
    assert res["attachments"] == [{"type": "escalation_form", "order_id": "NV549870"}]
