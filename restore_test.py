import sqlite3
from pathlib import Path

backup_dir = Path("backups")
backup_files = list(backup_dir.glob("agriculture_*.db"))

if not backup_files:
    raise FileNotFoundError("No backup files found!")

# Select the latest backup
backup_files = list(backup_dir.glob("agriculture_k8s_*.db"))

if not backup_files:
    raise FileNotFoundError("No Kubernetes backup files found!")

backup_file = max(
    backup_files,
    key=lambda file: file.stat().st_mtime
)

print("Selected backup:", backup_file.name)

test_database = Path("restore_test.db")

source = sqlite3.connect(str(backup_file))
destination = sqlite3.connect(str(test_database))

try:
    source.backup(destination)

    result = destination.execute(
        "PRAGMA integrity_check"
    ).fetchone()

    if result[0] != "ok":
        raise RuntimeError("Restore integrity check failed!")

    count = destination.execute(
        "SELECT COUNT(*) FROM farmers"
    ).fetchone()[0]

    print("Restore test completed successfully!")
    print("Backup file:", backup_file.name)
    print("Database integrity:", result[0])
    print("Restored farmer records:", count)

finally:
    destination.close()
    source.close()