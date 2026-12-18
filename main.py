
import os
import sqlite3
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from database import DATABASE_PATH, create_database

app = FastAPI(
    title="Agriculture FPO Management System",
    description="Manage farmers and agricultural products",
    version="1.0.0"
)


# ==================================================
# DATABASE AND INITIAL ADMIN SETUP
# ==================================================

create_database()


def bootstrap_admin() -> None:
    """Create the first admin using environment variables."""

    username = os.getenv(
        "BOOTSTRAP_ADMIN_USERNAME", ""
    ).strip()

    password = os.getenv(
        "BOOTSTRAP_ADMIN_PASSWORD", ""
    )

    if not username and not password:
        print("Admin bootstrap not configured.")
        return

    if not username or not password:
        raise RuntimeError(
            "Both admin bootstrap credentials are required."
        )

    if not 3 <= len(username) <= 50:
        raise RuntimeError(
            "Admin username must be 3-50 characters."
        )

    if not 12 <= len(password) <= 128:
        raise RuntimeError(
            "Admin password must be 12-128 characters."
        )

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
            print("Active admin already exists. Bootstrap skipped.")
            return

        existing_user = connection.execute(
            """
            SELECT user_id
            FROM users
            WHERE username = ?
            """,
            (username,)
        ).fetchone()

        if existing_user:
            raise RuntimeError(
                "Bootstrap username already exists."
            )

        connection.execute(
            """
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, 'admin')
            """,
            (username, hash_password(password))
        )

        connection.commit()
        print("Initial admin account created successfully.")

    except sqlite3.Error:
        connection.rollback()
        raise

    finally:
        connection.close()


bootstrap_admin()


# ==================================================
# REQUEST MODELS
# ==================================================

class Farmer(BaseModel):
    name: str = Field(min_length=2)
    mobile: str = Field(pattern=r"^[6-9][0-9]{9}$")
    village: str = Field(min_length=2)


class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=12, max_length=128)
    role: Literal["admin", "reviewer", "staff"]


class RetentionDecision(BaseModel):
    status: Literal["approved", "rejected"]
    decision_reason: str = Field(
        min_length=5,
        max_length=500
    )


# ==================================================
# AUTHENTICATION APIs
# ==================================================

@app.post("/auth/login")
def login(credentials: LoginRequest):
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        user = connection.execute(
            """
            SELECT user_id, username, password_hash, role, is_active
            FROM users
            WHERE username = ?
            """,
            (credentials.username.strip(),)
        ).fetchone()

        if user is None or not verify_password(
            credentials.password,
            user["password_hash"]
        ):
            raise HTTPException(
                status_code=401,
                detail="Incorrect username or password"
            )

        if user["is_active"] != 1:
            raise HTTPException(
                status_code=403,
                detail="This account is inactive"
            )

        access_token = create_access_token(user["user_id"])

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "username": user["username"],
            "role": user["role"]
        }

    finally:
        connection.close()


@app.get("/auth/me")
def read_current_user(
    current_user: Annotated[
        dict,
        Depends(get_current_user)
    ]
):
    return current_user


# ==================================================
# CHANGE PASSWORD API
# ==================================================

@app.post("/auth/change-password")
def change_password(
    request: ChangePasswordRequest,
    current_user: Annotated[
        dict,
        Depends(get_current_user)
    ]
):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        user = connection.execute(
            """
            SELECT password_hash
            FROM users
            WHERE user_id = ? AND is_active = 1
            """,
            (current_user["user_id"],)
        ).fetchone()

        if user is None:
            raise HTTPException(
                status_code=401,
                detail="User not found or inactive"
            )

        if not verify_password(
            request.current_password,
            user[0]
        ):
            raise HTTPException(
                status_code=400,
                detail="Current password is incorrect"
            )

        if verify_password(
            request.new_password,
            user[0]
        ):
            raise HTTPException(
                status_code=400,
                detail="New password must be different"
            )

        new_password_hash = hash_password(
            request.new_password
        )

        connection.execute(
            """
            UPDATE users
            SET password_hash = ?
            WHERE user_id = ?
            """,
            (
                new_password_hash,
                current_user["user_id"]
            )
        )

        connection.commit()

        return {
            "message": "Password changed successfully. Please log in again."
        }

    except sqlite3.Error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to change password"
        )

    finally:
        connection.close()


# ==================================================
# ADMIN USER MANAGEMENT
# ==================================================

@app.post("/users", status_code=201)
def create_user(
    user: UserCreate,
    current_user: Annotated[
        dict,
        Depends(require_roles("admin"))
    ]
):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        password_hash = hash_password(user.password)

        cursor = connection.execute(
            """
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, ?)
            """,
            (
                user.username.strip(),
                password_hash,
                user.role
            )
        )

        connection.commit()

        return {
            "message": "User created successfully",
            "user_id": cursor.lastrowid,
            "username": user.username.strip(),
            "role": user.role
        }

    except sqlite3.IntegrityError:
        connection.rollback()
        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        )

    except sqlite3.Error:
        connection.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create user"
        )

    finally:
        connection.close()


@app.get("/users")
def get_users(
    current_user: Annotated[
        dict,
        Depends(require_roles("admin"))
    ]
):
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        users = connection.execute(
            """
            SELECT user_id, username, role, is_active, created_at
            FROM users
            ORDER BY user_id
            """
        ).fetchall()

        return {
            "total_users": len(users),
            "users": [dict(user) for user in users]
        }

    finally:
        connection.close()


# ==================================================
# HOME PAGE AND HEALTH CHECK
# ==================================================

@app.get("/")
def home():
    return {
        "message": "Welcome to Agriculture FPO Management System"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Agriculture FPO Management System"
    }


# ==================================================
# FARMER MANAGEMENT APIs
# ==================================================

@app.post("/farmers")
def register_farmer(
    farmer: Farmer,
    current_user: Annotated[
        dict,
        Depends(require_roles("admin", "staff"))
    ]
):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        cursor = connection.execute(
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


@app.get("/farmers")
def get_farmers(
    current_user: Annotated[
        dict,
        Depends(require_roles("admin", "reviewer", "staff"))
    ]
):
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        farmers = connection.execute(
            """
            SELECT farmer_id, name, mobile, village, created_at
            FROM farmers
            WHERE is_deleted = 0
            """
        ).fetchall()

        return {
            "total_farmers": len(farmers),
            "farmers": [dict(row) for row in farmers]
        }

    finally:
        connection.close()


@app.delete("/farmers/{farmer_id}")
def delete_farmer(
    farmer_id: int,
    current_user: Annotated[
        dict,
        Depends(require_roles("admin", "staff"))
    ]
):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        farmer = connection.execute(
            """
            SELECT is_deleted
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

        if farmer[0] == 1:
            raise HTTPException(
                status_code=400,
                detail="Farmer is already deleted"
            )

        connection.execute(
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


@app.patch("/farmers/{farmer_id}/restore")
def restore_farmer(
    farmer_id: int,
    current_user: Annotated[
        dict,
        Depends(require_roles("admin", "staff"))
    ]
):
    connection = sqlite3.connect(DATABASE_PATH)

    try:
        farmer = connection.execute(
            """
            SELECT is_deleted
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

        if farmer[0] == 0:
            raise HTTPException(
                status_code=400,
                detail="Farmer is already active"
            )

        connection.execute(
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


# ==================================================
# RETENTION REVIEW APIs
# ==================================================

@app.post("/retention/reviews/{farmer_id}")
def create_retention_review(
    farmer_id: int,
    current_user: Annotated[
        dict,
        Depends(require_roles("admin", "staff"))
    ]
):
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


@app.get("/retention/reviews")
def get_retention_reviews(
    current_user: Annotated[
        dict,
        Depends(require_roles("admin", "reviewer"))
    ],
    status: str | None = None
):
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
            rows = connection.execute(
                query + """
                WHERE r.status = ?
                ORDER BY r.requested_at DESC
                """,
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

    finally:
        connection.close()


@app.patch("/retention/reviews/{review_id}/decision")
def decide_retention_review(
    review_id: int,
    decision: RetentionDecision,
    current_user: Annotated[
        dict,
        Depends(require_roles("admin", "reviewer"))
    ]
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
                current_user["username"],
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
            "reviewer_name": current_user["username"],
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
