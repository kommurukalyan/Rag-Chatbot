"""Authentication, authorisation, rate limiting, upload validation and security headers."""
import codecs
import hashlib
import hmac
import os
import re
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware

from . import store
from .config import settings
from .ingestion import ALLOWED

# ------------------------------------------------------------------ passwords (scrypt, standard library)
_N, _R, _P = 2**14, 8, 1


def check_password_strength(password: str) -> None:
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters.")


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, expected = stored.split("$")
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(digest.hex(), expected)
    except Exception:
        return False


_DUMMY_HASH = hash_password("not-a-real-password")  # lets login take the same time for unknown users


def authenticate(username: str, password: str) -> store.sqlite3.Row | None:
    row = store.get_user(username)
    if row is None or not row["active"]:
        verify_password(password, _DUMMY_HASH)  # burn the same time, reveal nothing
        return None
    return row if verify_password(password, row["password_hash"]) else None


def ensure_admin() -> None:
    """Create the first admin from ADMIN_USERNAME / ADMIN_PASSWORD when there are no users yet."""
    if store.user_count() > 0:
        return
    try:
        check_password_strength(settings.admin_password)
    except ValueError:
        raise RuntimeError(
            "No users exist yet. Set ADMIN_PASSWORD (at least 10 characters) in .env so the first admin can be created."
        )
    store.create_user(settings.admin_username, hash_password(settings.admin_password), "admin")


# ------------------------------------------------------------------ tokens
@dataclass
class User:
    username: str
    role: str


def create_token(username: str, role: str) -> str:
    now = int(time.time())
    claims = {"sub": username, "role": role, "iat": now, "exp": now + settings.token_ttl_minutes * 60}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


_bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> User:
    if creds is None:
        raise HTTPException(401, "Not signed in.", headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired or invalid. Please sign in again.", headers={"WWW-Authenticate": "Bearer"})
    row = store.get_user(str(claims.get("sub", "")))
    if row is None or not row["active"]:
        raise HTTPException(401, "This account is not active.", headers={"WWW-Authenticate": "Bearer"})
    return User(row["username"], row["role"])  # role comes from the database, not the token


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Admin access required.")
    return user


# ------------------------------------------------------------------ rate limiting
class RateLimiter:
    """Sliding-window limiter kept in memory (per process)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _trim(self, key: str, window: int, now: float) -> deque[float]:
        q = self._hits[key]
        while q and now - q[0] > window:
            q.popleft()
        return q

    def retry_after(self, key: str, limit: int, window: int) -> int:
        """Seconds to wait if `key` is over the limit, else 0. Does not record a hit."""
        now = time.monotonic()
        with self._lock:
            q = self._trim(key, window, now)
            return int(window - (now - q[0])) + 1 if len(q) >= limit else 0

    def hit(self, key: str) -> None:
        with self._lock:
            self._hits[key].append(time.monotonic())

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def enforce(self, key: str, limit: int, window: int = 60) -> None:
        wait = self.retry_after(key, limit, window)
        if wait:
            raise HTTPException(429, "Too many requests. Please slow down.", headers={"Retry-After": str(wait)})
        self.hit(key)


chat_limiter = RateLimiter()
login_limiter = RateLimiter()
LOGIN_WINDOW_SECONDS = 15 * 60


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# ------------------------------------------------------------------ uploads
def _safe_name(filename: str | None) -> str:
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(filename or "").name)[:100].strip()
    if not name or name.startswith("."):
        raise HTTPException(400, "Invalid file name.")
    return name


def validate_upload(filename: str | None, data: bytes) -> tuple[str, str]:
    """Check an uploaded file. Returns (display name, unique name to store on disk)."""
    name = _safe_name(filename)
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(400, f"Allowed types: {', '.join(sorted(ALLOWED))}")
    if not data:
        raise HTTPException(400, "The file is empty.")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
    if ext == ".pdf" and not data.startswith(b"%PDF-"):
        raise HTTPException(400, "This does not look like a real PDF.")
    if ext == ".docx" and not data.startswith(b"PK\x03\x04"):
        raise HTTPException(400, "This does not look like a real Word document.")
    if ext in (".txt", ".md"):
        head = data[:4096]
        try:
            codecs.getincrementaldecoder("utf-8")().decode(head, final=False)
        except UnicodeDecodeError:
            raise HTTPException(400, "Text files must be UTF-8.")
        if b"\x00" in head:
            raise HTTPException(400, "This does not look like a text file.")
    return name, f"{uuid.uuid4().hex[:8]}_{name}"


# ------------------------------------------------------------------ security headers
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        h = response.headers
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("X-Frame-Options", "DENY")
        h.setdefault("Referrer-Policy", "no-referrer")
        h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if request.url.path.startswith("/api"):
            h.setdefault("Cache-Control", "no-store")
        else:
            h.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        return response
