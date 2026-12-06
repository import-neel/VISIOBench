"""Lightweight SQLite + PBKDF2 + HMAC authentication for VISIOBENCH."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from backend.config import DATA_DIR, IS_VERCEL

DB_PATH = DATA_DIR / "visiobench_users.db"
SECRET_PATH = DATA_DIR / ".auth_secret"
TOKEN_TTL_SECONDS = 60 * 60 * 24 * 7

class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=4, max_length=160)
    password: str = Field(min_length=6, max_length=128)

class LoginRequest(BaseModel):
    email: str = Field(min_length=4, max_length=160)
    password: str = Field(min_length=1, max_length=128)

class AuthUser(BaseModel):
    id: int
    name: str
    email: str
    created_at: str

class AuthResponse(BaseModel):
    token: str
    user: AuthUser

def _get_db_path() -> Path:
    return DB_PATH

def _get_auth_secret() -> bytes:
    env_secret = os.getenv("VISIOBENCH_AUTH_SECRET", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")
    SECRET_PATH.parent.mkdir(parents=True, exist_ok=True)
    if SECRET_PATH.exists():
        return SECRET_PATH.read_text(encoding="utf-8").strip().encode("utf-8")
    generated = secrets.token_urlsafe(48)
    SECRET_PATH.write_text(generated, encoding="utf-8")
    return generated.encode("utf-8")

def _connect() -> sqlite3.Connection:
    path = _get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn

def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt_bytes = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 200_000)
    return f"pbkdf2_sha256${salt_bytes.hex()}${dk.hex()}"

def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt_hex, expected_hex = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        salt_bytes = bytes.fromhex(salt_hex)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 200_000)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False

def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

def _b64u_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + padding).encode("ascii"))

def create_session_token(user: AuthUser) -> str:
    payload: dict[str, Any] = {
        "sub": user.id,
        "name": user.name,
        "email": user.email,
        "created_at": user.created_at,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    encoded_payload = _b64u_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(_get_auth_secret(), encoded_payload.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded_payload}.{_b64u_encode(sig)}"

def verify_session_token(token: str) -> AuthUser | None:
    if not token or "." not in token:
        return None
    try:
        encoded_payload, encoded_sig = token.split(".", 1)
        expected_sig = hmac.new(
            _get_auth_secret(), encoded_payload.encode("ascii"), hashlib.sha256
        ).digest()
        provided_sig = _b64u_decode(encoded_sig)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        payload = json.loads(_b64u_decode(encoded_payload).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        user_id = int(payload["sub"])
        with _connect() as conn:
            row = conn.execute(
                "SELECT id, name, email, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            if row is not None:
                return AuthUser(
                    id=int(row["id"]),
                    name=str(row["name"]),
                    email=str(row["email"]),
                    created_at=str(row["created_at"]),
                )
        if IS_VERCEL:
            return AuthUser(
                id=user_id,
                name=str(payload.get("name") or "Researcher"),
                email=str(payload.get("email") or ""),
                created_at=str(payload.get("created_at") or ""),
            )
        return None
    except Exception:
        return None

def register_user(req: RegisterRequest) -> AuthResponse:
    norm_email = req.email.strip().lower()
    if "@" not in norm_email or "." not in norm_email.split("@")[-1]:
        raise ValueError("Please enter a valid email address.")
    clean_name = req.name.strip()
    if len(clean_name) < 2:
        raise ValueError("Name must be at least 2 characters.")

    pw_hash = _hash_password(req.password)
    now_iso = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (norm_email,)).fetchone()
        if existing is not None:
            raise FileExistsError("An account with this email already exists.")
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (clean_name, norm_email, pw_hash, now_iso),
        )
        conn.commit()
        user = AuthUser(
            id=int(cur.lastrowid),
            name=clean_name,
            email=norm_email,
            created_at=now_iso,
        )
    return AuthResponse(token=create_session_token(user), user=user)

def authenticate_user(req: LoginRequest) -> AuthResponse | None:
    norm_email = req.email.strip().lower()
    with _connect() as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?",
            (norm_email,),
        ).fetchone()
        if row is None:
            return None
        if not _verify_password(req.password, str(row["password_hash"])):
            return None
        user = AuthUser(
            id=int(row["id"]),
            name=str(row["name"]),
            email=str(row["email"]),
            created_at=str(row["created_at"]),
        )
    return AuthResponse(token=create_session_token(user), user=user)
