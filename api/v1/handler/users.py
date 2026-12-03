from __future__ import annotations

import base64
import hashlib
import secrets
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from psycopg2.pool import ThreadedConnectionPool

from api.v1.dao.users import UserDAO, UsernameAlreadyExistsError


router = APIRouter(prefix="/api/v1/users", tags=["users"])

_PASSWORD_HASH_ITERATIONS = 600_000


class UserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=100, strip_whitespace=True)
    password: str = Field(min_length=12, max_length=1024)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("username must not be empty")
        return normalized


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        _PASSWORD_HASH_ITERATIONS,
    )
    encoded_salt = base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
    encoded_digest = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return f"pbkdf2_sha256${_PASSWORD_HASH_ITERATIONS}${encoded_salt}${encoded_digest}"


def _connection(request: Request) -> tuple[ThreadedConnectionPool, Any]:
    pool: ThreadedConnectionPool | None = getattr(request.app.state, "pool", None)
    if pool is None:
        raise HTTPException(status_code=503, detail="Database connection unavailable")
    return pool, pool.getconn()


@router.post("", status_code=201)
def create_user(payload: UserCreate, request: Request):
    pool, connection = _connection(request)
    try:
        try:
            return UserDAO.create_user(
                connection,
                username=payload.username,
                password_hash=_hash_password(payload.password),
            )
        except UsernameAlreadyExistsError as exc:
            raise HTTPException(
                status_code=409,
                detail="username already exists",
            ) from exc
    finally:
        pool.putconn(connection)
