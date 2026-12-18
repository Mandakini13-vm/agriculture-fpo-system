
import sqlite3
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from database import DATABASE_PATH, create_database

app = FastAPI(
    title="Agriculture FPO Management System",
    description="Manage farmers and agricultural products",
    version="1.0.0"
)

# Create database when application starts
create_database()


# Farmer details format
class Farmer(BaseModel):
    name: str = Field(min_length=2)
    mobile: str = Field(pattern=r"^[6-9][0-9]{9}$")
    village: str = Field(min_length=2)


# Retention review decision format
class RetentionDecision(BaseModel):
    reviewer_name: str = Field(min_length=2, max_length=100)
    status: Literal["approved", "rejected"]
    decision_reason: str = Field(min_length=5, max_length=500)


# Home page
@app.get("/")
def home():
    return {
        "message": "Welcome to Agriculture FPO Management System"
    }


# Health check
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Agriculture FPO Management System"
    }


# Register a new farmer
@app.post("/farmers")
def register_farmer(farmer: Farmer):
    connection = sqlite3.connect(DATABASE_PATH)
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO farmers (name, mobile, village)
            VALUES (?, ?, ?)
            """,
            (farmer.name, farmer.mobile, farmer.village)
        )

        farmer_id = cursor.lastrowid
        connection.commit()

        return {
            "message": "Farmer registered successfully",
            "farmer_id": farmer_id,
            "name": farmer.name,
            "mobile": farmer.mobile,
            "village": farmer.village
        }

    except sqlite3.Error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to register farmer"
        )

    finally:
        connection.close()


# Display all active farmers
@app.get("/farmers")
def get_farmers():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT farmer_id, name, mobile, village, created_at
            FROM farmers
            WHERE is_deleted = 0
            """
        )

        farmers = [dict(row) for row in cursor.fetchall()]

        return {
            "total_farmers": len(farmers),
            "farmers": farmers
        }

    finally:
        connection.close()


# Soft delete a farmer
@app.delete("/farmers/{farmer_id}")
def delete_farmer(farmer_id: int):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT is_deleted FROM farmers WHERE farmer_id = ?",
            (farmer_id,)
        )

        farmer = cursor.fetchone()

        if farmer is None:
            raise HTTPException(
                status_code=404,
                detail="Farmer not found"
            )

        if farmer[0] == 1:
            raise HTTPException(
                status_code=400,
                detail="Farmer is already deleted"
            )

        cursor.execute(
            """
            UPDATE farmers
            SET is_deleted = 1,
                deleted_at = CURRENT_TIMESTAMP
            WHERE farmer_id = ?
            """,
            (farmer_id,)
        )

        connection.commit()

        return {
            "message": "Farmer soft-deleted successfully",
            "farmer_id": farmer_id
        }

    except sqlite3.Error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to delete farmer"
        )

    finally:
        connection.close()


# Restore a deleted farmer
@app.patch("/farmers/{farmer_id}/restore")
def restore_farmer(farmer_id: int):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT is_deleted FROM farmers WHERE farmer_id = ?",
            (farmer_id,)
        )

        farmer = cursor.fetchone()

        if farmer is None:
            raise HTTPException(
                status_code=404,
                detail="Farmer not found"
            )

        if farmer[0] == 0:
            raise HTTPException(
                status_code=400,
                detail="Farmer is already active"
            )

        cursor.execute(
            """
            UPDATE farmers
            SET is_deleted = 0,
                deleted_at = NULL
            WHERE farmer_id = ?
            """,
            (farmer_id,)
        )

        connection.commit()

        return {
            "message": "Farmer restored successfully",
            "farmer_id": farmer_id
        }

    except sqlite3.Error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to restore farmer"
        )

    finally:
        connection.close()


# Create a retention review request
@app.post("/retention/reviews/{farmer_id}")
def create_retention_review(farmer_id: int):
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        farmer = connection.execute(
            """
            SELECT
                farmer_id,
                name,
                created_at,
                is_deleted,
                CASE
                    WHEN created_at IS NOT NULL
                     AND datetime(created_at) <=
                         datetime('now', '-7 years')
                    THEN 1
                    ELSE 0
                END AS retention_eligible
            FROM farmers
            WHERE farmer_id = ?
            """,
            (farmer_id,)
        ).fetchone()

        if farmer is None:
            raise HTTPException(
                status_code=404,
                detail="Farmer not found"
            )

        if farmer["is_deleted"] != 1:
            raise HTTPException(
                status_code=400,
                detail="Only deleted farmers can be reviewed"
            )

        if farmer["retention_eligible"] != 1:
            raise HTTPException(
                status_code=400,
                detail="Farmer has not completed seven years"
            )

        cursor = connection.execute(
            """
            INSERT INTO retention_reviews (farmer_id)
            VALUES (?)
            """,
            (farmer_id,)
        )

        connection.commit()

        return {
            "message": "Retention review request created",
            "review_id": cursor.lastrowid,
            "farmer_id": farmer_id,
            "farmer_name": farmer["name"],
            "status": "pending"
        }

    except sqlite3.IntegrityError:
        connection.rollback()
        raise HTTPException(
            status_code=409,
            detail="A pending review already exists"
        )

    except sqlite3.Error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create retention review"
        )

    finally:
        connection.close()


# Display retention review requests
@app.get("/retention/reviews")
def get_retention_reviews(status: str | None = None):
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        if status not in (None, "pending", "approved", "rejected"):
            raise HTTPException(
                status_code=400,
                detail="Invalid review status"
            )

        query = """
            SELECT
                r.review_id,
                r.farmer_id,
                f.name AS farmer_name,
                f.created_at,
                r.status,
                r.requested_at,
                r.reviewer_name,
                r.decision_reason,
                r.decided_at
            FROM retention_reviews r
            JOIN farmers f ON r.farmer_id = f.farmer_id
        """

        if status is not None:
            query += " WHERE r.status = ?"

            rows = connection.execute(
                query + " ORDER BY r.requested_at DESC",
                (status,)
            ).fetchall()

        else:
            rows = connection.execute(
                query + " ORDER BY r.requested_at DESC"
            ).fetchall()

        return {
            "total_reviews": len(rows),
            "reviews": [dict(row) for row in rows]
        }

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Unable to fetch retention reviews"
        )

    finally:
        connection.close()


# Approve or reject a retention review
@app.patch("/retention/reviews/{review_id}/decision")
def decide_retention_review(
    review_id: int,
    decision: RetentionDecision
):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        cursor = connection.execute(
            """
            UPDATE retention_reviews
            SET status = ?,
                reviewer_name = ?,
                decision_reason = ?,
                decided_at = CURRENT_TIMESTAMP
            WHERE review_id = ?
              AND status = 'pending'
            """,
            (
                decision.status,
                decision.reviewer_name,
                decision.decision_reason,
                review_id
            )
        )

        if cursor.rowcount == 0:
            exists = connection.execute(
                """
                SELECT 1
                FROM retention_reviews
                WHERE review_id = ?
                """,
                (review_id,)
            ).fetchone()

            if exists is None:
                raise HTTPException(
                    status_code=404,
                    detail="Review request not found"
                )

            raise HTTPException(
                status_code=409,
                detail="This review has already been decided"
            )

        connection.commit()

        return {
            "message": "Retention review decision saved",
            "review_id": review_id,
            "status": decision.status,
            "reviewer_name": decision.reviewer_name,
            "decision_reason": decision.decision_reason
        }

    except sqlite3.Error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to save retention decision"
        )

    finally:
        connection.close()



