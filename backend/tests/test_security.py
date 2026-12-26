from app.db.database import fetch_one


def login(client, username):
    res = client.post("/login", json={"username": username, "password": "demo1234"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def refund(client, headers, order_id, **extra):
    body = {"message": f"Please refund order {order_id}", **extra}
    res = client.post("/tickets", json=body, headers=headers)
    assert res.status_code == 200
    return res.json()


def status(order_id):
    return fetch_one("SELECT status FROM orders WHERE order_id = ?", (order_id,))["status"]


def approve(client, headers, ticket):
    return client.post(
        f"/tickets/{ticket['thread_id']}/approve", json={"decision": "approved"}, headers=headers
    )


def test_login_required_and_wrong_password_rejected(client):
    assert client.get("/tickets").status_code == 401
    assert client.post("/tickets", json={"message": "hi"}).status_code == 401
    assert client.get("/tickets", headers={"Authorization": "Bearer fake"}).status_code == 401
    res = client.post("/login", json={"username": "amina", "password": "wrong"})
    assert res.status_code == 401


def test_cannot_refund_another_customers_order(client):
    ticket = refund(client, login(client, "omar"), "ORD-DEMO-SMALL")
    assert "not found" in ticket["final_response"]
    assert status("ORD-DEMO-SMALL") == "delivered"


def test_customer_id_in_body_is_ignored(client):
    ticket = refund(client, login(client, "omar"), "ORD-DEMO-SMALL", customer_id="CUST-DEMO1")
    assert ticket["customer_id"] == "CUST-DEMO2"
    assert status("ORD-DEMO-SMALL") == "delivered"


def test_tickets_are_private(client):
    amina, omar = login(client, "amina"), login(client, "omar")
    ticket = refund(client, amina, "ORD-DEMO-SMALL")
    assert client.get("/tickets", headers=omar).json() == []
    assert client.get(f"/tickets/{ticket['thread_id']}", headers=omar).status_code == 404
    assert client.get(f"/tickets/{ticket['thread_id']}", headers=amina).status_code == 200
    assert len(client.get("/tickets", headers=login(client, "operator")).json()) == 1


def test_only_operator_can_approve(client):
    amina = login(client, "amina")
    ticket = refund(client, amina, "ORD-DEMO-LARGE")
    assert ticket["awaiting_human"]
    assert approve(client, amina, ticket).status_code == 403
    assert status("ORD-DEMO-LARGE") == "delivered"
    assert approve(client, login(client, "operator"), ticket).status_code == 200
    assert status("ORD-DEMO-LARGE") == "refunded"


def test_same_order_cannot_be_refunded_twice(client):
    amina, operator = login(client, "amina"), login(client, "operator")
    first = refund(client, amina, "ORD-DEMO-LARGE")
    second = refund(client, amina, "ORD-DEMO-LARGE")
    assert approve(client, operator, first).json()["final_status"] == "resolved"
    assert approve(client, operator, second).json()["final_status"] == "escalated"
    third = refund(client, amina, "ORD-DEMO-LARGE")
    assert "already refunded" in third["final_response"]


def test_auto_refund_is_saved(client):
    refund(client, login(client, "amina"), "ORD-DEMO-SMALL")
    assert status("ORD-DEMO-SMALL") == "refunded"
