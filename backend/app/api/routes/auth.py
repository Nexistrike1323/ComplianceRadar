from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_user, get_db, rate_limit, require_permission
from app.core.security import ROLE_PERMISSIONS, create_access_token, hash_password, verify_password
from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso

router = APIRouter(prefix="/api/auth", tags=["auth"])
users_router = APIRouter(prefix="/api/users", tags=["users"])


class SetupAdminRequest(BaseModel):
    email: str = Field(..., min_length=5)
    full_name: str = Field(..., min_length=2)
    password: str = Field(..., min_length=8)


class LoginRequest(BaseModel):
    email: str
    password: str


class CreateUserRequest(BaseModel):
    email: str = Field(..., min_length=5)
    full_name: str = Field(..., min_length=2)
    password: str = Field(..., min_length=8)
    role_name: str = "Sales User"


class UpdateUserRequest(BaseModel):
    full_name: Optional[str] = None
    role_name: Optional[str] = None
    is_active: Optional[bool] = None


@router.get("/setup-status")
def setup_status(store: SQLiteStore = Depends(get_db)):
    admin = store.query_one("SELECT id FROM users WHERE role_name = 'Administrator' LIMIT 1")
    profile = store.query_one("SELECT config_json FROM integration_configs WHERE provider = 'company_profile'")
    return {
        "has_admin": admin is not None,
        "company_profile": profile["config_json"] if profile else "{}",
    }


@router.post("/setup-admin", dependencies=[Depends(rate_limit(20, 60))])
def setup_admin(body: SetupAdminRequest, store: SQLiteStore = Depends(get_db)):
    existing = store.query_one("SELECT id FROM users LIMIT 1")
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Initial administrator already exists.")

    role = store.query_one("SELECT id FROM roles WHERE name = 'Administrator'")
    user_id = new_uuid_str()
    now = utcnow_iso()
    pw_hash = hash_password(body.password)
    store.execute(
        """
        INSERT INTO users (id, email, full_name, password_hash, role_id, role_name, is_active, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, 'Administrator', 1, ?, ?)
        """,
        (user_id, body.email.strip().lower(), body.full_name.strip(), pw_hash, role["id"] if role else None, now, now),
    )
    store.add_audit_log(body.email.strip().lower(), "setup_admin", "user", user_id)
    token = create_access_token(user_id, body.email.strip().lower(), "Administrator")
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user_id, "email": body.email.strip().lower(), "full_name": body.full_name.strip(), "role_name": "Administrator"},
    }


@router.post("/login", dependencies=[Depends(rate_limit(30, 60))])
def login(body: LoginRequest, store: SQLiteStore = Depends(get_db)):
    user = store.query_one("SELECT * FROM users WHERE email = ?", (body.email.strip().lower(),))
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user["is_active"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled.")

    store.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (utcnow_iso(), user["id"]))
    store.add_audit_log(user["email"], "login", "user", user["id"])
    token = create_access_token(user["id"], user["email"], user["role_name"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role_name": user["role_name"],
            "permissions": ROLE_PERMISSIONS.get(user["role_name"], []),
        },
    }


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {
        **user,
        "permissions": ROLE_PERMISSIONS.get(user["role_name"], []),
    }


@users_router.get("")
def list_users(
    _user: dict = Depends(require_permission("users:read")),
    store: SQLiteStore = Depends(get_db),
):
    rows = store.query_all("SELECT id, email, full_name, role_name, is_active, last_login_at, created_at FROM users ORDER BY created_at DESC")
    return {"items": rows, "roles": list(ROLE_PERMISSIONS.keys())}


@users_router.post("")
def create_user(
    body: CreateUserRequest,
    actor: dict = Depends(require_permission("users:write")),
    store: SQLiteStore = Depends(get_db),
):
    if body.role_name not in ROLE_PERMISSIONS:
        raise HTTPException(status_code=400, detail=f"Invalid role '{body.role_name}'.")
    existing = store.query_one("SELECT id FROM users WHERE email = ?", (body.email.strip().lower(),))
    if existing:
        raise HTTPException(status_code=409, detail="Email already exists.")
    role = store.query_one("SELECT id FROM roles WHERE name = ?", (body.role_name,))
    uid = new_uuid_str()
    now = utcnow_iso()
    store.execute(
        """
        INSERT INTO users (id, email, full_name, password_hash, role_id, role_name, is_active, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
        """,
        (uid, body.email.strip().lower(), body.full_name.strip(), hash_password(body.password), role["id"] if role else None, body.role_name, now, now),
    )
    store.add_audit_log(actor["email"], "create_user", "user", uid, {"role": body.role_name})
    return store.query_one("SELECT id, email, full_name, role_name, is_active, created_at FROM users WHERE id = ?", (uid,))


@users_router.patch("/{user_id}")
def update_user(
    user_id: str,
    body: UpdateUserRequest,
    actor: dict = Depends(require_permission("users:write")),
    store: SQLiteStore = Depends(get_db),
):
    target = store.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    full_name = body.full_name.strip() if body.full_name else target["full_name"]
    role_name = body.role_name if body.role_name else target["role_name"]
    if role_name not in ROLE_PERMISSIONS:
        raise HTTPException(status_code=400, detail="Invalid role.")
    is_active = int(body.is_active) if body.is_active is not None else target["is_active"]
    store.execute(
        "UPDATE users SET full_name = ?, role_name = ?, is_active = ?, updated_at = ? WHERE id = ?",
        (full_name, role_name, is_active, utcnow_iso(), user_id),
    )
    store.add_audit_log(actor["email"], "update_user", "user", user_id, {"role": role_name, "is_active": bool(is_active)})
    return store.query_one("SELECT id, email, full_name, role_name, is_active, created_at FROM users WHERE id = ?", (user_id,))
