def test_faqs_all_and_search(client):
    assert len(client.get("/api/faqs").json()) == 50
    hits = client.get("/api/faqs", params={"q": "when will I receive my refund"}).json()
    assert hits[0]["category"] == "Payments" and hits[0]["source"] == "payments_faq.md"
    assert 0 < hits[0]["score"] <= 1
    assert all(f["category"] == "Shipping" for f in client.get("/api/faqs", params={"category": "Shipping"}).json())


def test_escalation_queued_without_gmail(client):
    body = {"name": "Alex", "email": "alex@example.com", "subject": "Help", "message": "Package is late", "order_id": "NV558721"}
    r = client.post("/api/escalations", json=body)
    assert r.status_code == 201
    t = r.json()
    assert t["ticket_id"].startswith("ESC-") and t["status"] == "queued" and t["channel"] == "gmail"
    assert client.get(f"/api/escalations/{t['ticket_id']}").json() == t
    assert [x["ticket_id"] for x in client.get("/api/escalations").json()] == [t["ticket_id"]]


def test_escalation_validation(client):
    r = client.post("/api/escalations", json={"name": "A", "email": "not-an-email", "subject": "x", "message": "y"})
    assert r.status_code == 422
