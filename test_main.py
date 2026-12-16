
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_home():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["message"] == "Welcome to Agriculture FPO Management System"


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_get_farmers():
    response = client.get("/farmers")
    assert response.status_code == 200
    assert "farmers" in response.json()
    assert "total_farmers" in response.json()
