
import sqlite3

import pytest
from fastapi.testclient import TestClient

import auth
import database
import main
from auth import create_access_token, hash_password


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "main_test.db"

    monkeypatch.setattr(database, "DATABASE_PATH", str(db_path))
    monkeypatch.setattr(main, "DATABASE_PATH", str(db_path))
    monkeypatch.setattr(auth, "DATABASE_PATH", str(db_path))

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-only-secret-key-with-more-than-32-characters"
    )

    database.create_database()

    connection = sqlite3.connect(db_path)

    cursor = connection.execute(
        """
        INSERT INTO users (username, password_hash, role)
        VALUES (?, ?, ?)
        """,
        (
            "test_admin",
            hash_password("TestAdminPassword123!"),
            "admin"
        )
    )

    connection.commit()
    user_id = cursor.lastrowid
    connection.close()

    token = create_access_token(user_id)

    with TestClient(main.app) as test_client:
        test_client.headers.update({
            "Authorization": f"Bearer {token}"
        })
        yield test_client


def test_home(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == (
        "Welcome to Agriculture FPO Management System"
    )


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_get_farmers(client):
    response = client.get("/farmers")

    assert response.status_code == 200
    assert "farmers" in response.json()
    assert "total_farmers" in response.json()


def test_admin_login(client):
    response = client.post(
        "/auth/login",
        json={
            "username": "test_admin",
            "password": "TestAdminPassword123!"
        }
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert "access_token" in response.json()


def test_current_user(client):
    response = client.get("/auth/me")

    assert response.status_code == 200
    assert response.json()["username"] == "test_admin"
    assert response.json()["role"] == "admin"


def test_farmers_requires_authentication():
    with TestClient(main.app) as anonymous_client:
        response = anonymous_client.get("/farmers")

    assert response.status_code == 401
def test_change_password(client):
    response = client.post(
        "/auth/change-password",
        json={
            "current_password": "TestAdminPassword123!",
            "new_password": "NewTestAdminPassword456!"
        }
    )

    assert response.status_code == 200

    old_login = client.post(
        "/auth/login",
        json={
            "username": "test_admin",
            "password": "TestAdminPassword123!"
        }
    )

    assert old_login.status_code == 401

    new_login = client.post(
        "/auth/login",
        json={
            "username": "test_admin",
            "password": "NewTestAdminPassword456!"
        }
    )

    assert new_login.status_code == 200
