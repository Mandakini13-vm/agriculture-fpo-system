
import sqlite3

import pytest


def test_permanent_farmer_deletion_is_blocked(tmp_path):
    db_path = tmp_path / "test_agriculture.db"
    connection = sqlite3.connect(db_path)

    try:
        connection.execute("""
            CREATE TABLE farmers (
                farmer_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TRIGGER prevent_farmer_delete
            BEFORE DELETE ON farmers
            BEGIN
                SELECT RAISE(ABORT, 'Permanent deletion is not allowed');
            END;
        """)

        connection.execute(
            "INSERT INTO farmers (farmer_id, name) VALUES (1, 'Test Farmer')"
        )
        connection.commit()

        with pytest.raises(
            sqlite3.IntegrityError,
            match="Permanent deletion is not allowed"
        ):
            connection.execute("DELETE FROM farmers WHERE farmer_id = 1")

        count = connection.execute(
            "SELECT COUNT(*) FROM farmers"
        ).fetchone()[0]

        assert count == 1

    finally:
        connection.close()


def test_seven_year_old_soft_deleted_farmer_is_retained(tmp_path):
    db_path = tmp_path / "retention_test.db"
    connection = sqlite3.connect(db_path)

    try:
        connection.execute("""
            CREATE TABLE farmers (
                farmer_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                created_at TEXT,
                is_deleted INTEGER DEFAULT 0,
                deleted_at TEXT
            )
        """)

        connection.execute("""
            CREATE TRIGGER prevent_farmer_delete
            BEFORE DELETE ON farmers
            BEGIN
                SELECT RAISE(ABORT, 'Permanent deletion is not allowed');
            END;
        """)

        connection.execute("""
            INSERT INTO farmers
            (farmer_id, name, created_at, is_deleted, deleted_at)
            VALUES (1, 'Test Farmer', '2018-01-01 00:00:00', 1,
                    '2019-01-01 00:00:00')
        """)
        connection.commit()

        with pytest.raises(
            sqlite3.IntegrityError,
            match="Permanent deletion is not allowed"
        ):
            connection.execute("DELETE FROM farmers WHERE farmer_id = 1")

        count = connection.execute(
            "SELECT COUNT(*) FROM farmers WHERE farmer_id = 1"
        ).fetchone()[0]

        assert count == 1

    finally:
        connection.close()
