"""Passwords, PINs, tokens and a simple login throttle.

Token kinds (all JWT, HS256, signed with YVM_SECRET_KEY):
- access, role=admin:   {"typ":"access","role":"admin","pwv":<password version>}
  Changing the admin password changes pwv, so old admin tokens stop working.
- access, role=profile: {"typ":"access","role":"profile","pid":<profile id>}
- media:                {"typ":"media", "role":..., "pid":...}  short-lived, sent as ?t=
  in video/thumbnail URLs because <video> and AVPlayer cannot easily send headers.
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.config import get_settings

ALGORITHM = "HS256"
ADMIN_TOKEN_TTL = timedelta(days=7)
PROFILE_TOKEN_TTL = timedelta(days=90)
MEDIA_TOKEN_TTL = timedelta(hours=12)
PIN_RE = re.compile(r"^(\d{4}|\d{6})$")  # new PINs: 4 or 6 digits (older 5-digit PINs still sign in)

_hasher = PasswordHasher()


# ------------------------------------------------------------------ hashing


def hash_secret(plain: str) -> str:
    return _hasher.hash(plain)


def verify_secret(stored_hash: str, plain: str) -> bool:
    try:
        return _hasher.verify(stored_hash, plain)
    except (VerifyMismatchError, InvalidHashError):
        return False


def password_version(password_hash: str) -> str:
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


# ------------------------------------------------------------------- tokens


@dataclass(frozen=True)
class Principal:
    role: str  # "admin" | "profile"
    profile_id: int | None = None
    pwv: str | None = None

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def _encode(payload: dict, ttl: timedelta) -> tuple[str, int]:
    now = datetime.now(UTC)
    body = payload | {"iat": now, "exp": now + ttl}
    return jwt.encode(body, get_settings().secret_key, algorithm=ALGORITHM), int(ttl.total_seconds())


def create_admin_token(pwv: str) -> tuple[str, int]:
    return _encode({"typ": "access", "role": "admin", "pwv": pwv}, ADMIN_TOKEN_TTL)


def create_profile_token(profile_id: int) -> tuple[str, int]:
    return _encode({"typ": "access", "role": "profile", "pid": profile_id}, PROFILE_TOKEN_TTL)


def create_media_token(principal: Principal) -> str:
    payload = {"typ": "media", "role": principal.role}
    if principal.profile_id is not None:
        payload["pid"] = principal.profile_id
    if principal.pwv is not None:
        payload["pwv"] = principal.pwv  # admin: old media links stop working after a password change
    return _encode(payload, MEDIA_TOKEN_TTL)[0]


def decode_token(token: str, expected_type: str) -> Principal | None:
    try:
        data = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    if data.get("typ") != expected_type or data.get("role") not in {"admin", "profile"}:
        return None
    if data["role"] == "profile" and not isinstance(data.get("pid"), int):
        return None
    return Principal(role=data["role"], profile_id=data.get("pid"), pwv=data.get("pwv"))


# ----------------------------------------------------------------- throttle


class LoginThrottle:
    """Blocks a key (e.g. "admin" or "profile:3") after too many failures in a window.

    In-memory and per-process: enough for a home server with one API process.
    """

    def __init__(self, max_failures: int = 5, window_seconds: int = 300):
        self.max_failures = max_failures
        self.window = window_seconds
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def _recent(self, key: str, now: float) -> list[float]:
        items = [t for t in self._failures.get(key, []) if now - t < self.window]
        self._failures[key] = items
        return items

    def is_blocked(self, key: str) -> bool:
        with self._lock:
            return len(self._recent(key, time.monotonic())) >= self.max_failures

    def record_failure(self, key: str) -> None:
        with self._lock:
            now = time.monotonic()
            self._recent(key, now).append(now)

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._failures.clear()
            else:
                self._failures.pop(key, None)


login_throttle = LoginThrottle()
