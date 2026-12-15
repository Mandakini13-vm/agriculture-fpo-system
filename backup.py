
import sqlite3
from pathlib import Path
from datetime import datetime

# Database and backup locations
DATABASE = Path("agriculture.db")
BACKUP_DIR = Path("backups")

def create_backup():
    if not DATABASE.exists():
        raise FileNotFoundError("Agriculture database not found!")

    BACKUP_DIR.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = BACKUP_DIR / f"agriculture_{timestamp}.db"

    source = sqlite3.connect(str(DATABASE))
    destination = sqlite3.connect(str(backup_file))

    try:
        source.backup(destination)

        result = destination.execute(
            "PRAGMA integrity_check"
        ).fetchone()

        if result[0] != "ok":
            raise RuntimeError("Backup integrity check failed!")

        print("Backup created successfully!")
        print(f"Backup file: {backup_file}")
        print(f"File size: {backup_file.stat().st_size} bytes")

    finally:
        destination.close()
        source.close()


if __name__ == "__main__":
    create_backup()
