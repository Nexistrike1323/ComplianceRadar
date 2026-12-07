from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from typing import Any, Dict, List, Optional

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

PBKDF2_ITERATIONS = 260_000

ROLE_PERMISSIONS: Dict[str, List[str]] = {
    "Administrator": [
        "accounts:read", "accounts:write", "accounts:delete",
        "contacts:read", "contacts:write",
        "signals:read", "signals:write", "signals:verify",
        "scoring:read", "scoring:configure",
        "ai:run", "ai:configure",
        "leads:read", "leads:write", "leads:approve",
        "integrations:read", "integrations:configure", "integrations:sync",
        "automation:read", "automation:run", "automation:schedule",
        "diagnostics:read", "diagnostics:stacktrace", "diagnostics:export",
        "settings:read", "settings:write",
        "users:read", "users:write",
        "audit:read",
        "backup:read", "backup:execute",
    ],
    "Manager": [
        "accounts:read", "accounts:write",
        "contacts:read", "contacts:write",
        "signals:read", "signals:write", "signals:verify",
        "scoring:read", "scoring:configure",
        "ai:run",
        "leads:read", "leads:write", "leads:approve",
        "integrations:read", "integrations:sync",
        "automation:read", "automation:run", "automation:schedule",
        "diagnostics:read", "diagnostics:export",
        "settings:read",
        "users:read",
        "audit:read",
        "backup:read",
    ],
    "Sales User": [
        "accounts:read", "accounts:write",
        "contacts:read", "contacts:write",
        "signals:read", "signals:verify",
        "scoring:read",
        "ai:run",
        "leads:read", "leads:write",
        "integrations:read",
        "automation:read",
        "diagnostics:read",
    ],
    "Read-only User": [
        "accounts:read",
        "contacts:read",
        "signals:read",
        "scoring:read",
        "leads:read",
        "integrations:read",
        "automation:read",
        "diagnostics:read",
    ],
}


def has_permission(role: str, permission: str) -> bool:
    perms = ROLE_PERMISSIONS.get(role, [])
    return permission in perms


def hash_password(password: str) -> str:
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iter_s, salt_b64, dk_b64 = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_s)
        salt = base64.b64decode(salt_b64.encode())
        expected = base64.b64decode(dk_b64.encode())
        computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(computed, expected)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode((data + padding).encode("ascii"))


def create_access_token(
    user_id: str,
    email: str,
    role: str,
    expires_minutes: Optional[int] = None,
) -> str:
    settings = get_settings()
    exp_mins = expires_minutes if expires_minutes is not None else settings.jwt_expire_minutes
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "iat": now,
        "exp": now + exp_mins * 60,
        "jti": secrets.token_hex(12),
    }
    h_enc = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_enc = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_enc}.{p_enc}".encode("ascii")
    sig = hmac.new(settings.app_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_enc}.{p_enc}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> Dict[str, Any]:
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token format")
    h_enc, p_enc, s_enc = parts
    signing_input = f"{h_enc}.{p_enc}".encode("ascii")
    expected_sig = hmac.new(settings.app_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    actual_sig = _b64url_decode(s_enc)
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid token signature")
    payload = json.loads(_b64url_decode(p_enc).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token expired")
    return payload


def _get_fernet() -> Fernet:
    settings = get_settings()
    raw_key = settings.encryption_key.strip()
    if raw_key:
        try:
            return Fernet(raw_key.encode("utf-8"))
        except Exception:
            pass
    # Derive deterministic 32-byte Fernet key from APP_SECRET_KEY if ENCRYPTION_KEY is unset
    digest = hashlib.sha256(settings.app_secret_key.encode("utf-8")).digest()
    derived = base64.urlsafe_b64encode(digest)
    return Fernet(derived)


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        raise ValueError("Failed to decrypt credential; encryption key mismatch.")


def mask_secret(secret: str) -> str:
    if not secret:
        return ""
    if len(secret) <= 8:
        return "*" * len(secret)
    return f"{secret[:4]}{'*' * (len(secret) - 8)}{secret[-4:]}"


_SECRET_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"(pat-[a-z]{2,4}-[A-Za-z0-9\-]{8,})", re.IGNORECASE),
    re.compile(r"(https://hooks\.slack\.com/services/[A-Za-z0-9/_-]+)", re.IGNORECASE),
    re.compile(r"(sk-ant-[A-Za-z0-9\-_]+)", re.IGNORECASE),
]


def redact_secrets(text: str) -> str:
    if not text:
        return text
    out = text
    for pat in _SECRET_PATTERNS:
        out = pat.sub(lambda m: m.group(1)[:6] + "***REDACTED***" if m.lastindex else "***REDACTED***", out)
    return out
