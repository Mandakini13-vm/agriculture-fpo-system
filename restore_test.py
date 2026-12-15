
import sqlite3
from pathlib import Path

backup_file = Path("backups/agriculture_20261215_164650.db")
test_database = Path("restore_test.db")

if not backup_file.exists():
    raise FileNotFoundError("Backup file not found!")

source = sqlite3.connect(str(backup_file))
destination = sqlite3.connect(str(test_database))

try:
    source.backup(destination)

    result = destination.execute(
        "PRAGMA integrity_check"
    ).fetchone()

    count = destination.execute(
        "SELECT COUNT(*) FROM farmers"
    ).fetchone()[0]

    print("Restore test completed!")
    print("Database integrity:", result[0])
    print("Restored farmer records:", count)

finally:
    destination.close()
    source.close()
