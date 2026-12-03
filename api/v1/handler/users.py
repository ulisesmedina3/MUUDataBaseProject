from __future__ import annotations

import base64
import binascii
import hmac
import hashlib
import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field, field_validator
from psycopg2.pool import ThreadedConnectionPool

from api.v1.dao.users import UserDAO, UsernameAlreadyExistsError


router = APIRouter(prefix="/api/v1/users", tags=["users"])
_basic_auth = HTTPBasic()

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


class UserLogin(BaseModel):
    username: str = Field(min_length=1, max_length=100, strip_whitespace=True)
    password: str = Field(min_length=1, max_length=1024)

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


def _verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, rounds, encoded_salt, encoded_digest = encoded_hash.split("$")
        if algorithm != "pbkdf2_sha256" or int(rounds) != _PASSWORD_HASH_ITERATIONS:
            return False

        salt = base64.b64decode(
            encoded_salt + "=" * (-len(encoded_salt) % 4),
            altchars=b"-_",
            validate=True,
        )
        expected_digest = base64.b64decode(
            encoded_digest + "=" * (-len(encoded_digest) % 4),
            altchars=b"-_",
            validate=True,
        )
    except (ValueError, binascii.Error):
        return False

    if len(salt) != 16 or len(expected_digest) != hashlib.sha256().digest_size:
        return False

    actual_digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        _PASSWORD_HASH_ITERATIONS,
    )
    return hmac.compare_digest(actual_digest, expected_digest)


_DUMMY_PASSWORD_HASH = _hash_password("dummy-password-for-unknown-user")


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


@router.post("/login", status_code=200)
def login_user(payload: UserLogin, request: Request):
    pool, connection = _connection(request)
    try:
        user_credentials = UserDAO.get_user_for_login(
            connection,
            username=payload.username,
        )
        if user_credentials is None:
            _verify_password(payload.password, _DUMMY_PASSWORD_HASH)
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password",
            )

        user, password_hash = user_credentials
        if not _verify_password(payload.password, password_hash):
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password",
            )
        return user
    finally:
        pool.putconn(connection)


@router.delete("/me", status_code=200)
def delete_user(
    request: Request,
    credentials: HTTPBasicCredentials = Depends(_basic_auth),
):
    pool, connection = _connection(request)
    try:
        with connection:
            user_credentials = UserDAO.get_user_for_deletion(
                connection,
                username=credentials.username.strip(),
            )
            if user_credentials is None:
                _verify_password(credentials.password, _DUMMY_PASSWORD_HASH)
                raise HTTPException(
                    status_code=401,
                    detail="Invalid username or password",
                    headers={"WWW-Authenticate": "Basic"},
                )

            user, password_hash = user_credentials
            if not _verify_password(credentials.password, password_hash):
                raise HTTPException(
                    status_code=401,
                    detail="Invalid username or password",
                    headers={"WWW-Authenticate": "Basic"},
                )

            UserDAO.delete_user(connection, user.user_id)
        return {
            "message": "User deleted successfully",
            "user_id": user.user_id,
        }
    finally:
        pool.putconn(connection)
