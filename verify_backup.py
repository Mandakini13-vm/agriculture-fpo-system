import sqlite3
from pathlib import Path

backup_dir = Path("backups")
backup_files = list(backup_dir.glob("agriculture_*.db"))

if not backup_files:
    raise FileNotFoundError("No backup files found!")

# Select the newest backup automatically
backup_file = max(backup_files, key=lambda file: file.stat().st_mtime)

connection = sqlite3.connect(str(backup_file))

try:
    result = connection.execute(
        "PRAGMA integrity_check"
    ).fetchone()

    if result[0] != "ok":
        raise RuntimeError("Backup verification failed!")

    tables = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()

    table_names = [table[0] for table in tables]

    if "farmers" not in table_names:
        raise RuntimeError("Farmers table not found in backup!")

    count = connection.execute(
        "SELECT COUNT(*) FROM farmers"
    ).fetchone()[0]

    print("Backup verification successful!")
    print("Backup file:", backup_file.name)
    print("Database integrity:", result[0])
    print("Tables:", table_names)
    print("Farmers stored in backup:", count)

finally:
    connection.close()