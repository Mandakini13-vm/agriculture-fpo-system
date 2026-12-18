
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import auth
import database
import main
from auth import create_access_token, hash_password


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "approval_test.db"

    monkeypatch.setattr(database, "DATABASE_PATH", str(db_path))
    monkeypatch.setattr(main, "DATABASE_PATH", str(db_path))
    monkeypatch.setattr(auth, "DATABASE_PATH", str(db_path))

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-only-secret-key-with-more-than-32-characters"
    )

    database.create_database()

    connection = sqlite3.connect(db_path)

    now = datetime.now(UTC)

    old_date = (
        now - timedelta(days=8 * 365)
    ).strftime("%Y-%m-%d %H:%M:%S")

    recent_date = (
        now - timedelta(days=2 * 365)
    ).strftime("%Y-%m-%d %H:%M:%S")

    deleted_at = now.strftime("%Y-%m-%d %H:%M:%S")

    connection.executemany(
        """
        INSERT INTO farmers
        (farmer_id, name, mobile, village,
         created_at, is_deleted, deleted_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (1, "Eligible Farmer", "9876543210",
             "Village A", old_date, 1, deleted_at),

            (2, "Recent Farmer", "9876543211",
             "Village B", recent_date, 1, deleted_at),

            (3, "Active Farmer", "9876543212",
             "Village C", old_date, 0, None),

            (4, "Second Eligible Farmer", "9876543213",
             "Village D", old_date, 1, deleted_at),
        ]
    )

    test_users = [
        ("test_admin", "TestAdminPassword123!", "admin"),
        ("test_reviewer", "TestReviewerPassword123!", "reviewer"),
        ("test_staff", "TestStaffPassword123!", "staff"),
    ]

    for username, password, role in test_users:
        connection.execute(
            """
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, ?)
            """,
            (username, hash_password(password), role)
        )

    connection.commit()

    admin_id = connection.execute(
        "SELECT user_id FROM users WHERE username = ?",
        ("test_admin",)
    ).fetchone()[0]

    connection.close()

    admin_token = create_access_token(admin_id)

    with TestClient(main.app) as test_client:
        test_client.headers.update({
            "Authorization": f"Bearer {admin_token}"
        })
        yield test_client


def login_headers(client, username, password):
    response = client.post(
        "/auth/login",
        json={
            "username": username,
            "password": password
        }
    )

    assert response.status_code == 200

    return {
        "Authorization": f"Bearer {response.json()['access_token']}"
    }


def test_create_and_list_retention_review(client):
    response = client.post("/retention/reviews/1")

    assert response.status_code == 200
    assert response.json()["status"] == "pending"

    review_id = response.json()["review_id"]

    pending = client.get("/retention/reviews?status=pending")

    assert pending.status_code == 200
    assert pending.json()["total_reviews"] == 1
    assert pending.json()["reviews"][0]["review_id"] == review_id


def test_duplicate_pending_review_is_blocked(client):
    first = client.post("/retention/reviews/1")
    second = client.post("/retention/reviews/1")

    assert first.status_code == 200
    assert second.status_code == 409


def test_review_request_requires_eligible_deleted_farmer(client):
    recent = client.post("/retention/reviews/2")
    active = client.post("/retention/reviews/3")

    assert recent.status_code == 400
    assert active.status_code == 400


def test_approve_review_and_keep_farmer_record(client):
    response = client.post("/retention/reviews/1")
    review_id = response.json()["review_id"]

    decision = client.patch(
        f"/retention/reviews/{review_id}/decision",
        json={
            "status": "approved",
            "decision_reason": "Record reviewed for retention"
        }
    )

    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"
    assert decision.json()["reviewer_name"] == "test_admin"

    connection = sqlite3.connect(main.DATABASE_PATH)

    farmer = connection.execute(
        """
        SELECT is_deleted
        FROM farmers
        WHERE farmer_id = 1
        """
    ).fetchone()

    connection.close()

    assert farmer is not None
    assert farmer[0] == 1

    second_decision = client.patch(
        f"/retention/reviews/{review_id}/decision",
        json={
            "status": "rejected",
            "decision_reason": "Trying a second decision"
        }
    )

    assert second_decision.status_code == 409


def test_reject_retention_review(client):
    response = client.post("/retention/reviews/4")
    review_id = response.json()["review_id"]

    decision = client.patch(
        f"/retention/reviews/{review_id}/decision",
        json={
            "status": "rejected",
            "decision_reason": "Record requires further review"
        }
    )

    assert decision.status_code == 200
    assert decision.json()["status"] == "rejected"

    rejected = client.get("/retention/reviews?status=rejected")

    assert rejected.status_code == 200
    assert rejected.json()["total_reviews"] == 1


def test_reviewer_can_view_and_decide_review(client):
    response = client.post("/retention/reviews/1")
    review_id = response.json()["review_id"]

    reviewer_headers = login_headers(
        client,
        "test_reviewer",
        "TestReviewerPassword123!"
    )

    pending = client.get(
        "/retention/reviews?status=pending",
        headers=reviewer_headers
    )

    assert pending.status_code == 200

    decision = client.patch(
        f"/retention/reviews/{review_id}/decision",
        headers=reviewer_headers,
        json={
            "status": "approved",
            "decision_reason": "Reviewed by authorized reviewer"
        }
    )

    assert decision.status_code == 200
    assert decision.json()["reviewer_name"] == "test_reviewer"


def test_staff_cannot_view_retention_reviews(client):
    staff_headers = login_headers(
        client,
        "test_staff",
        "TestStaffPassword123!"
    )

    response = client.get(
        "/retention/reviews",
        headers=staff_headers
    )

    assert response.status_code == 403


def test_staff_cannot_approve_retention_review(client):
    response = client.post("/retention/reviews/1")
    review_id = response.json()["review_id"]

    staff_headers = login_headers(
        client,
        "test_staff",
        "TestStaffPassword123!"
    )

    decision = client.patch(
        f"/retention/reviews/{review_id}/decision",
        headers=staff_headers,
        json={
            "status": "approved",
            "decision_reason": "Staff approval attempt"
        }
    )

    assert decision.status_code == 403

