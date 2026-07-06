"""Lightweight file-backed auth for Prism server mode.

Mirrors the Resonance web auth model (users, sessions, invite codes) using only
the Python standard library: scrypt password hashing, random session tokens, and
JSON files under data/. Auth is only enforced when Settings.auth_enabled is set
(server mode), so the local desktop launch stays password-free.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path

from prism.settings import DATA_DIR

USERS_FILE = DATA_DIR / "users.json"
SESSIONS_FILE = DATA_DIR / "sessions.json"
INVITES_FILE = DATA_DIR / "invites.json"

SESSION_COOKIE = "prism_session"
SESSION_TTL_SECONDS = 7 * 24 * 60 * 60  # 7 days

# scrypt cost parameters (n must be a power of two).
_SCRYPT = {"n": 16384, "r": 8, "p": 1, "dklen": 64}

_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# JSON helpers
# ---------------------------------------------------------------------------

def _read(path: Path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback


def _write(path: Path, data) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)
    return f"{salt.hex()}:{digest.hex()}"


def verify_hash(password: str, stored: str) -> bool:
    if ":" not in stored:
        return False
    salt_hex, hash_hex = stored.split(":", 1)
    try:
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except ValueError:
        return False
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)
    return hmac.compare_digest(digest, expected)


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def get_users() -> list[dict]:
    return _read(USERS_FILE, [])


def find_user(username: str) -> dict | None:
    for user in get_users():
        if user.get("username") == username:
            return user
    return None


def has_admin() -> bool:
    return any(u.get("role") == "admin" for u in get_users())


def create_user(username: str, password: str, role: str = "user") -> dict:
    username = username.strip()
    if not username:
        raise ValueError("Username is required")
    with _LOCK:
        users = get_users()
        if any(u.get("username") == username for u in users):
            raise ValueError("Username already exists")
        user = {
            "username": username,
            "password_hash": hash_password(password),
            "role": role,
            "created_at": time.time(),
        }
        users.append(user)
        _write(USERS_FILE, users)
    return user


def verify_password(username: str, password: str) -> dict | None:
    user = find_user(username)
    if not user:
        return None
    if not verify_hash(password, user.get("password_hash", "")):
        return None
    return user


def delete_user(username: str) -> bool:
    with _LOCK:
        users = get_users()
        remaining = [u for u in users if u.get("username") != username]
        if len(remaining) == len(users):
            return False
        _write(USERS_FILE, remaining)
    return True


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

def _get_sessions() -> list[dict]:
    return _read(SESSIONS_FILE, [])


def create_session(username: str) -> str:
    token = secrets.token_hex(32)
    now = time.time()
    with _LOCK:
        sessions = [s for s in _get_sessions() if s.get("expires_at", 0) > now]
        sessions.append({
            "token": token,
            "username": username,
            "created_at": now,
            "expires_at": now + SESSION_TTL_SECONDS,
        })
        _write(SESSIONS_FILE, sessions)
    return token


def validate_session(token: str) -> dict | None:
    if not token:
        return None
    now = time.time()
    for session in _get_sessions():
        if secrets.compare_digest(session.get("token", ""), token) and session.get("expires_at", 0) > now:
            return find_user(session.get("username", ""))
    return None


def destroy_session(token: str) -> None:
    if not token:
        return
    with _LOCK:
        sessions = [s for s in _get_sessions() if s.get("token") != token]
        _write(SESSIONS_FILE, sessions)


# ---------------------------------------------------------------------------
# Invite codes
# ---------------------------------------------------------------------------

def list_invites() -> list[dict]:
    return _read(INVITES_FILE, [])


def create_invite(created_by: str) -> str:
    code = secrets.token_hex(4)  # 8 hex chars
    with _LOCK:
        invites = list_invites()
        invites.append({
            "code": code,
            "created_by": created_by,
            "created_at": time.time(),
            "used_by": None,
        })
        _write(INVITES_FILE, invites)
    return code


def use_invite(code: str, username: str) -> bool:
    code = (code or "").strip().lower()
    with _LOCK:
        invites = list_invites()
        for invite in invites:
            if invite.get("code") == code and not invite.get("used_by"):
                invite["used_by"] = username
                _write(INVITES_FILE, invites)
                return True
    return False


def revoke_invite(code: str) -> bool:
    with _LOCK:
        invites = list_invites()
        remaining = [i for i in invites if i.get("code") != code]
        if len(remaining) == len(invites):
            return False
        _write(INVITES_FILE, remaining)
    return True


# ---------------------------------------------------------------------------
# Auto-setup admin from env
# ---------------------------------------------------------------------------

def auto_setup_admin() -> None:
    if has_admin():
        return
    user = os.environ.get("PRISM_ADMIN_USER")
    password = os.environ.get("PRISM_ADMIN_PASS")
    if user and password:
        try:
            create_user(user, password, "admin")
        except ValueError:
            pass
