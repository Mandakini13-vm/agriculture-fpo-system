
import sqlite3
from pathlib import Path

from database import DATABASE_PATH


def generate_retention_report(database_path=DATABASE_PATH):
    database_file = Path(database_path)

    if not database_file.exists():
        raise FileNotFoundError(
            f"Database not found: {database_file}"
        )

    connection = sqlite3.connect(str(database_file))
    connection.row_factory = sqlite3.Row

    try:
        # Keep the report read-only
        connection.execute("PRAGMA query_only = ON")

        total_deleted = connection.execute(
            """
            SELECT COUNT(*)
            FROM farmers
            WHERE is_deleted = 1
            """
        ).fetchone()[0]

        eligible_records = connection.execute(
            """
            SELECT farmer_id, name, created_at, deleted_at
            FROM farmers
            WHERE is_deleted = 1
              AND created_at IS NOT NULL
              AND datetime(created_at) <=
                  datetime('now', '-7 years')
            ORDER BY datetime(created_at)
            """
        ).fetchall()

        print("\nAGRICULTURE FPO - RETENTION REPORT")
        print("-----------------------------------")
        print("Total soft-deleted farmers:", total_deleted)
        print(
            "Records completing 7 years:",
            len(eligible_records)
        )

        if not eligible_records:
            print("\nNo records are currently eligible for review.")

        else:
            print("\nRecords requiring retention review:")

            for farmer in eligible_records:
                print("------------------------------")
                print("Farmer ID:", farmer["farmer_id"])
                print("Name:", farmer["name"])
                print("Created At:", farmer["created_at"])
                print("Deleted At:", farmer["deleted_at"])
                print("Status: Requires authorized review")

        print("\nNo records were deleted or modified.")
        print("Report completed successfully!")

        return eligible_records

    finally:
        connection.close()


if __name__ == "__main__":
    generate_retention_report()
