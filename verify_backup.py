
import sqlite3
from pathlib import Path

backup_file = Path("backups/agriculture_20261215_164650.db")

if not backup_file.exists():
    raise FileNotFoundError("Backup file not found!")

connection = sqlite3.connect(str(backup_file))

try:
    result = connection.execute("PRAGMA integrity_check").fetchone()

    if result[0] != "ok":
        raise RuntimeError("Backup verification failed!")

    tables = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()

    print("Backup verification successful!")
    print("Database integrity:", result[0])
    print("Tables:", tables)

finally:
        count = connection.execute(
        "SELECT COUNT(*) FROM farmers"
    ).fetchone()[0]
        print("Farmers stored in backup:", count)