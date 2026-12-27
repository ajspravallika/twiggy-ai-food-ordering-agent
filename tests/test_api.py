"""REST API over real HTTP. Skipped when FastAPI is not installed."""
import threading
import time

import pytest

pytest.importorskip("fastapi")
import httpx
import uvicorn
from app.api import create_api
from conftest import fixture_store

URL = "http://127.0.0.1:8768"


@pytest.fixture(scope="module")
def http():
    app = create_api(fixture_store(), "test-only-secret-that-is-at-least-32-chars", URL, URL)
    server = uvicorn.Server(uvicorn.Config(app, port=8768, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    with httpx.Client(base_url=URL, trust_env=False) as client:
        yield client
    server.should_exit = True
    thread.join(5)


def test_register_login_order_cancel(http):
    body = {"email": "a@b.com", "password": "password123", "diet": "veg", "city": "Hyderabad"}
    assert http.post("/api/auth/register", json=body).status_code == 200
    token = http.post("/api/auth/login", json=body).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    assert http.get("/api/cart").status_code in (401, 403)
    assert http.get("/api/restaurants", headers=auth).json()
    assert http.get("/api/restaurants/r1/menu", headers=auth).status_code == 200
    assert http.post("/api/cart/items", headers=auth, json={"dish_id": "meat"}).status_code == 400
    assert http.post("/api/cart/items", headers=auth, json={"dish_id": "veg"}).status_code == 200
    assert http.put("/api/cart/items/veg", headers=auth, json={"quantity": 2}).json()["subtotal"] == 400
    cid = http.post("/api/orders/preview", headers=auth).json()["confirmation_id"]
    order = http.post("/api/orders", headers=auth, json={"confirmation_id": cid}).json()
    assert http.post(f"/api/orders/{order['order_id']}/cancel", headers=auth).json()["status"] == "CANCELLED"


def test_mounted_routes(http):
    assert http.get("/health").json() == {"status": "ok"}
    body = {"diet": "veg", "allergens": [], "city": "Hyderabad", "budget": 500}
    assert "token" in http.post("/api/eval/token", json=body).json()
    assert http.post("/mcp", json={}).status_code == 401
