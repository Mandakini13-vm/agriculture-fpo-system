
import os
import sqlite3

DATABASE_PATH = os.getenv("DATABASE_PATH", "agriculture.db")


def create_database():
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        cursor = connection.cursor()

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

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS prevent_farmer_delete
            BEFORE DELETE ON farmers
            BEGIN
                SELECT RAISE(ABORT, 'Permanent deletion is not allowed');
            END;
        """)

        connection.commit()
        print("Farmer database created successfully!")

    except sqlite3.Error:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    create_database()
