
import sqlite3
from datetime import UTC, datetime, timedelta

from retention_report import generate_retention_report


def test_retention_eligibility_report(tmp_path):
    db_path = tmp_path / "test_retention.db"

    connection = sqlite3.connect(db_path)

    connection.execute("""
        CREATE TABLE farmers (
            farmer_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            created_at TEXT,
            is_deleted INTEGER DEFAULT 0,
            deleted_at TEXT
        )
    """)

    now = datetime.now(UTC)

    old_date = (
        now - timedelta(days=8 * 365)
    ).strftime("%Y-%m-%d %H:%M:%S")

    recent_date = (
        now - timedelta(days=2 * 365)
    ).strftime("%Y-%m-%d %H:%M:%S")

    connection.executemany(
        """
        INSERT INTO farmers
        (farmer_id, name, created_at, is_deleted, deleted_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        [
            (1, "Old Farmer", old_date, 1, "2020-01-01"),
            (2, "Recent Farmer", recent_date, 1, "2026-01-01"),
            (3, "Active Farmer", old_date, 0, None),
        ]
    )

    connection.commit()
    connection.close()

    eligible = generate_retention_report(db_path)

    assert len(eligible) == 1
    assert eligible[0]["farmer_id"] == 1
    assert eligible[0]["name"] == "Old Farmer"
