from __future__ import annotations

from datetime import datetime
from typing import Any

import psycopg2
from pydantic import BaseModel


class User(BaseModel):
    user_id: int
    username: str
    created_at: datetime


class UsernameAlreadyExistsError(Exception):
    """Raised when a username is already registered."""


class UserDAO:
    @staticmethod
    def create_user(
        connection: Any,
        username: str,
        password_hash: str,
    ) -> User:
        try:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO users (username, password_hash)
                        VALUES (%s, %s)
                        RETURNING user_id, username, created_at
                        """,
                        (username, password_hash),
                    )
                    row = cursor.fetchone()
        except psycopg2.errors.UniqueViolation as exc:
            raise UsernameAlreadyExistsError from exc

        return User(
            user_id=row[0],
            username=row[1],
            created_at=row[2],
        )

    @staticmethod
    def get_user_for_login(
        connection: Any,
        username: str,
    ) -> tuple[User, str] | None:
        with connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT user_id, username, password_hash, created_at
                    FROM users
                    WHERE username = %s
                    """,
                    (username,),
                )
                row = cursor.fetchone()

        if row is None:
            return None

        return (
            User(
                user_id=row[0],
                username=row[1],
                created_at=row[3],
            ),
            row[2],
        )

    @staticmethod
    def get_user_for_deletion(
        connection: Any,
        username: str,
    ) -> tuple[User, str] | None:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT user_id, username, password_hash, created_at
                FROM users
                WHERE username = %s
                FOR UPDATE
                """,
                (username,),
            )
            row = cursor.fetchone()

        if row is None:
            return None

        return (
            User(
                user_id=row[0],
                username=row[1],
                created_at=row[3],
            ),
            row[2],
        )

    @staticmethod
    def delete_user(connection: Any, user_id: int) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM users WHERE user_id = %s",
                (user_id,),
            )
