from __future__ import annotations

import time
from collections import defaultdict
from typing import Any, Callable, Dict, List

from fastapi import Depends, Header, HTTPException, Request, status

from app.core.security import decode_access_token, has_permission
from app.db.sqlite_store import SQLiteStore, get_store

_RATE_BUCKETS: Dict[str, List[float]] = defaultdict(list)


def get_db() -> SQLiteStore:
    return get_store()


def rate_limit(max_requests: int = 120, window_seconds: int = 60) -> Callable[[Request], None]:
    def _checker(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        key = f"{client_ip}:{request.url.path}"
        now = time.monotonic()
        bucket = [t for t in _RATE_BUCKETS[key] if now - t < window_seconds]
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait before retrying.",
            )
        bucket.append(now)
        _RATE_BUCKETS[key] = bucket

    return _checker


def get_current_user(
    authorization: str = Header(default=""),
    store: SQLiteStore = Depends(get_db),
) -> Dict[str, Any]:
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization Bearer token.",
        )
    token = authorization[7:].strip()
    try:
        payload = decode_access_token(token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    user = store.query_one("SELECT id, email, full_name, role_name, is_active FROM users WHERE id = ?", (payload["sub"],))
    if not user or not user["is_active"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or not found.")
    return user


def require_permission(permission: str) -> Callable[[Dict[str, Any]], Dict[str, Any]]:
    def _dep(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        if not has_permission(user["role_name"], permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission '{permission}' required for role '{user['role_name']}'.",
            )
        return user

    return _dep
