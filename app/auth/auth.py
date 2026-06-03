"""
Authentication module — JWT-based login, no external services.

Users are stored in a local JSON file (data/users.json).
Passwords are hashed with bcrypt via passlib.
Tokens are signed JWT (HS256) with a secret key.

Default admin account: admin / shipmail2026
"""

import json
import os
import hashlib
import hmac
import base64
import time
from datetime import datetime, timezone, timedelta
from typing import Optional

# ---------------------------------------------------------------------------
# Simple password hashing without passlib (uses stdlib only)
# ---------------------------------------------------------------------------

def _hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash password with PBKDF2-HMAC-SHA256."""
    if salt is None:
        salt = base64.b64hex if False else base64.b64encode(os.urandom(16)).decode()
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 260000)
    return f"{salt}${base64.b64encode(dk).decode()}"


def _verify_password(password: str, hashed: str) -> bool:
    """Verify password against stored hash."""
    try:
        salt, _ = hashed.split('$', 1)
        return hmac.compare_digest(hashed, _hash_password(password, salt))
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Simple JWT (no python-jose dependency — pure stdlib)
# ---------------------------------------------------------------------------

SECRET_KEY = os.environ.get("SECRET_KEY", "shipmail-secret-key-ime-2026-change-in-prod")
ALGORITHM  = "HS256"
TOKEN_EXPIRE_HOURS = 8

def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()

def _b64url_decode(s: str) -> bytes:
    pad = 4 - len(s) % 4
    return base64.urlsafe_b64decode(s + '=' * (pad % 4))

def create_token(username: str, role: str = "user") -> str:
    import json as _json
    header  = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64url_encode(json.dumps({
        "sub": username,
        "role": role,
        "exp": int(time.time()) + TOKEN_EXPIRE_HOURS * 3600,
        "iat": int(time.time()),
    }).encode())
    sig_input = f"{header}.{payload}".encode()
    sig = _b64url_encode(hmac.new(SECRET_KEY.encode(), sig_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"

def verify_token(token: str) -> Optional[dict]:
    """Returns payload dict if valid, None if invalid/expired."""
    try:
        parts = token.split('.')
        if len(parts) != 3:
            return None
        header, payload, sig = parts
        sig_input = f"{header}.{payload}".encode()
        expected = _b64url_encode(hmac.new(SECRET_KEY.encode(), sig_input, hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return None
        import json as _json
        data = _json.loads(_b64url_decode(payload))
        if data.get("exp", 0) < time.time():
            return None
        return data
    except Exception:
        return None


# ---------------------------------------------------------------------------
# User store
# ---------------------------------------------------------------------------

USERS_FILE = "data/users.json"

def _load_users() -> dict:
    if not os.path.exists(USERS_FILE):
        return {}
    with open(USERS_FILE) as f:
        return json.load(f)

def _save_users(users: dict):
    os.makedirs("data", exist_ok=True)
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f, indent=2)

def _ensure_default_admin():
    users = _load_users()
    if "admin" not in users:
        users["admin"] = {
            "password_hash": _hash_password("shipmail2026"),
            "role": "admin",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        _save_users(users)

def authenticate_user(username: str, password: str) -> Optional[dict]:
    _ensure_default_admin()
    users = _load_users()
    user = users.get(username)
    if not user:
        return None
    if not _verify_password(password, user["password_hash"]):
        return None
    return {"username": username, "role": user.get("role", "user")}


def register_user(username: str, password: str, role: str = "user") -> dict:
    """
    Create a new user. Returns dict with success/error.
    Username must be 3-30 chars, alphanumeric + underscore only.
    Password must be at least 6 chars.
    """
    import re
    _ensure_default_admin()

    username = username.strip().lower()

    if not re.match(r'^[a-zA-Z0-9_]{3,30}$', username):
        return {"ok": False, "error": "Username must be 3-30 characters (letters, numbers, underscore only)"}

    if len(password) < 6:
        return {"ok": False, "error": "Password must be at least 6 characters"}

    users = _load_users()
    if username in users:
        return {"ok": False, "error": "Username already taken"}

    users[username] = {
        "password_hash": _hash_password(password),
        "role": role,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _save_users(users)
    return {"ok": True, "username": username, "role": role}


def get_current_user(token: str) -> Optional[dict]:
    return verify_token(token)
