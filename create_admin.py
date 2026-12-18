
import sqlite3
from getpass import getpass

from auth import hash_password
from database import DATABASE_PATH, create_database


def create_admin():
    create_database()

    username = input("Enter admin username: ").strip()

    if len(username) < 3 or len(username) > 50:
        print("Username must be between 3 and 50 characters.")
        return

    password = getpass("Enter admin password: ")

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        return

    confirm_password = getpass("Confirm admin password: ")

    if password != confirm_password:
        print("Passwords do not match.")
        return

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        existing_admin = connection.execute(
            """
            SELECT user_id
            FROM users
            WHERE role = 'admin' AND is_active = 1
            LIMIT 1
            """
        ).fetchone()

        if existing_admin:
            print("An active admin already exists.")
            print("Create additional users through the admin API.")
            return

        password_hash = hash_password(password)

        connection.execute(
            """
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, 'admin')
            """,
            (username, password_hash)
        )

        connection.commit()

        print("\nAdmin account created successfully!")
        print("Username:", username)
        print("Role: admin")
        print("Password stored securely using Argon2.")

    except sqlite3.IntegrityError:
        connection.rollback()
        print("This username already exists.")

    except sqlite3.Error:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    create_admin()
