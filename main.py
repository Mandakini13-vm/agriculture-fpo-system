
import sqlite3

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

