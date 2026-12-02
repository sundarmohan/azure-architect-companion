from __future__ import annotations

import asyncio
import hashlib
import re
import secrets
from time import monotonic
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import Database


LOCAL_ISSUER = "local"
SECURE_COOKIE = "__Host-monitorai_v3_session"
DEV_COOKIE = "monitorai_v3_dev_session"
SESSION_SECONDS = 8 * 3600
USERNAME_RULE = re.compile(r"^[a-z0-9][a-z0-9._@+-]{2,119}$")
TOKEN_RULE = re.compile(r"^[A-Za-z0-9_-]{43}$")
PASSWORD_MINIMUM = 12
PASSWORD_MAXIMUM = 256
HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)


class PasswordWork:
    def __init__(self) -> None:
        self._slots = asyncio.Semaphore(3)
        self._dummy: str | None = None
        self._attempts: dict[str, tuple[float, int]] = {}

    def limit_login(self, request: Request) -> None:
        address = request.client.host if request.client else "unknown"
        now = monotonic()
        if len(self._attempts) >= 4096:
            self._attempts = {key: item for key, item in self._attempts.items() if item[0] > now}
            if len(self._attempts) >= 4096 and address not in self._attempts:
                raise HTTPException(429, "Try signing in again later", headers={"Retry-After": "60"})
        expiry, count = self._attempts.get(address, (now + 60, 0))
        if expiry <= now:
            expiry, count = now + 60, 0
        if count >= 12:
            raise HTTPException(429, "Try signing in again later", headers={"Retry-After": str(max(1, int(expiry - now)))})
        self._attempts[address] = expiry, count + 1

    async def hash(self, password: str) -> str:
        async with self._slots:
            return await run_in_threadpool(HASHER.hash, password)

    async def verify(self, digest: str | None, password: str) -> bool:
        async with self._slots:
            if digest is None and self._dummy is None:
                self._dummy = await run_in_threadpool(HASHER.hash, secrets.token_urlsafe(32))
            try:
                valid = await run_in_threadpool(HASHER.verify, digest or self._dummy, password)
                return digest is not None and valid
            except (VerificationError, InvalidHashError):
                return False


def normalize_username(value: str) -> str:
    username = value.strip().lower()
    if not USERNAME_RULE.fullmatch(username):
        raise ValueError("Invalid username")
    return username


def require_browser_write(request: Request) -> None:
    origin = request.app.state.settings.public_origin
    if (request.headers.get("X-MonitorAI-Request") != "1"
        or request.headers.get("Sec-Fetch-Site") not in (None, "same-origin")
        or (origin is not None and request.headers.get("Origin") != origin)):
        raise HTTPException(403, "Same-origin request verification is required")


def session_cookie_name(request: Request) -> str:
    return DEV_COOKIE if request.app.state.settings.insecure_local_cookie else SECURE_COOKIE


def session_digest(request: Request) -> bytes | None:
    token = request.cookies.get(session_cookie_name(request))
    return token_hash(token) if token and TOKEN_RULE.fullmatch(token) else None


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def issue_cookie(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        session_cookie_name(request), token, max_age=SESSION_SECONDS,
        secure=not request.app.state.settings.insecure_local_cookie,
        httponly=True, samesite="strict", path="/",
    )


def clear_cookie(request: Request, response: Response) -> None:
    response.delete_cookie(
        session_cookie_name(request), path="/",
        secure=not request.app.state.settings.insecure_local_cookie, httponly=True, samesite="strict",
    )


async def session_subject(database: Database, digest: bytes) -> UUID | None:
    if database.engine is None:
        raise HTTPException(503, "Local identity storage is temporarily unavailable")
    try:
        async with asyncio.timeout(5), database.transaction() as connection:
            return await connection.scalar(text("SELECT public.v3_local_session_read(:digest)"), {"digest": digest})
    except (OSError, SQLAlchemyError, TimeoutError):
        raise HTTPException(503, "Local identity storage is temporarily unavailable") from None
