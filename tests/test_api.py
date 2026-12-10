from fastapi.testclient import TestClient
from app import app

client = TestClient(app)

def test_health():
    assert client.get("/health").json() == {"status": "ok"}

def test_product_validation():
    response = client.post("/products", json={"name": "Bad", "price": -1, "stock": 2})
    assert response.status_code == 422

def test_good_evening():
    response = client.get("/good-evening")
    assert response.status_code == 200
    assert response.text == "Good evening"
    assert response.headers["content-type"] == "text/plain; charset=utf-8"

def test_landing_page_credit():
    response = client.get("/")
    assert response.status_code == 200
    assert "Created by Irina Wulf on Dec 2026" in response.text
    assert response.headers["content-type"] == "text/html; charset=utf-8"
