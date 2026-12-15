
import sqlite3

def create_database():

    connection = sqlite3.connect("agriculture.db")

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

    connection.commit()
    connection.close()

    print("Farmer database created successfully!")


if __name__ == "__main__":
    create_database()
