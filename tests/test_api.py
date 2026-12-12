import pytest
from fastapi.testclient import TestClient

from app.main import app, store


@pytest.fixture(autouse=True)
def clean_store():
    store._orders.clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)


def create(client, **overrides):
    body = {"customer": "acme", "item": "widget", "quantity": 3} | overrides
    return client.post("/orders", json=body)


def test_health_and_ready(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json() == {"status": "ready"}


def test_metrics_exposed(client):
    client.get("/health")
    body = client.get("/metrics").text
    assert "http_requests_total" in body
    assert "http_request_duration_seconds" in body


def test_create_and_get_order(client):
    resp = create(client)
    assert resp.status_code == 201
    order = resp.json()
    assert order["status"] == "pending"
    assert client.get(f"/orders/{order['id']}").json()["item"] == "widget"


@pytest.mark.parametrize("quantity", [0, -1, 1001])
def test_rejects_invalid_quantity(client, quantity):
    assert create(client, quantity=quantity).status_code == 422


def test_list_orders(client):
    create(client)
    create(client, item="gadget")
    assert [o["item"] for o in client.get("/orders").json()] == ["widget", "gadget"]


def test_ship_then_cancel_is_conflict(client):
    order_id = create(client).json()["id"]
    assert client.post(f"/orders/{order_id}/ship").json()["status"] == "shipped"
    assert client.post(f"/orders/{order_id}/cancel").status_code == 409


def test_unknown_action_and_missing_order(client):
    order_id = create(client).json()["id"]
    assert client.post(f"/orders/{order_id}/refund").status_code == 400
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"/orders/{missing}").status_code == 404
    assert client.post(f"/orders/{missing}/ship").status_code == 404


def test_delete_pending_order(client):
    order_id = create(client).json()["id"]
    resp = client.delete(f"/orders/{order_id}")
    assert resp.status_code == 204
    assert resp.content == b""
    assert client.get(f"/orders/{order_id}").status_code == 404


@pytest.mark.parametrize("action", ["ship", "cancel"])
def test_delete_non_pending_order_is_conflict(client, action):
    order_id = create(client).json()["id"]
    client.post(f"/orders/{order_id}/{action}")
    assert client.delete(f"/orders/{order_id}").status_code == 409
    assert client.get(f"/orders/{order_id}").status_code == 200


def test_delete_unknown_order(client):
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.delete(f"/orders/{missing}").status_code == 404


def test_version(client):
    assert "version" in client.get("/version").json()
