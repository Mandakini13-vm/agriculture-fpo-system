
import os
import sqlite3

DATABASE_PATH = os.getenv("DATABASE_PATH", "agriculture.db")


def create_database():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        connection.execute("PRAGMA foreign_keys = ON")
        cursor = connection.cursor()

        # Farmers table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS farmers (
                farmer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                mobile TEXT NOT NULL,
                village TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                is_deleted INTEGER DEFAULT 0,
                deleted_at TEXT
            )
        """)

        # Prevent permanent deletion of farmer records
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS prevent_farmer_delete
            BEFORE DELETE ON farmers
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Permanent deletion is not allowed'
                );
            END;
        """)

        # Retention review table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS retention_reviews (
                review_id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'approved', 'rejected')),
                requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reviewer_name TEXT,
                decision_reason TEXT,
                decided_at TEXT,
                FOREIGN KEY (farmer_id)
                    REFERENCES farmers(farmer_id)
            )
        """)

        # Allow only one pending review per farmer
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            one_pending_review_per_farmer
            ON retention_reviews(farmer_id)
            WHERE status = 'pending'
        """)

        # User authentication and roles
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL
                    CHECK(role IN ('admin', 'reviewer', 'staff')),
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK(is_active IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()
        print("Database created successfully!")

    except sqlite3.Error:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    create_database()
