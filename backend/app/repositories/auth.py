from dataclasses import dataclass
from typing import Any
from uuid import UUID
from datetime import datetime

from psycopg import Connection
from psycopg.errors import UniqueViolation


@dataclass(frozen=True)
class AuthUser:
    user_id: UUID
    athlete_id: UUID
    email: str
    password_hash: str


class EmailAlreadyExistsError(Exception):
    pass


class NoAthleteFoundError(Exception):
    pass


class SessionAlreadyExistsError(Exception):
    pass


def create_user_with_athlete(
    conn: Connection[Any], email: str, password_hash: str
) -> AuthUser:
    email = email.strip().lower()

    with conn.transaction():
        try:
            user_row = conn.execute(
                "INSERT INTO users (email, password_hash) VALUES (%s, %s) RETURNING id",
                (email, password_hash),
            ).fetchone()

            if user_row is None:
                raise RuntimeError("Insert did not return an ID")

        except UniqueViolation as exc:
            raise EmailAlreadyExistsError("Email already exists") from exc

        athlete_row = conn.execute(
            "INSERT INTO athletes (user_id) VALUES (%s) RETURNING id",
            (user_row[0],),
        ).fetchone()

        if athlete_row is None:
            raise RuntimeError("Insert did not return an ID")

    return AuthUser(
        user_id=user_row[0],
        athlete_id=athlete_row[0],
        email=email,
        password_hash=password_hash,
    )


def get_user_by_email(conn: Connection[Any], email: str) -> AuthUser | None:
    user_row = conn.execute(
        "SELECT u.id, a.id, u.email, u.password_hash \
        FROM users u \
        LEFT JOIN athletes a ON a.user_id = u.id \
        WHERE LOWER(u.email) = LOWER(%s)",
        (email.strip(),),
    ).fetchone()

    if user_row is None:
        return None

    if user_row[1] is None:
        raise NoAthleteFoundError("No athlete found for user id")

    user_id, athlete_id, email, password_hash = user_row

    return AuthUser(
        user_id=user_id,
        athlete_id=athlete_id,
        email=email,
        password_hash=password_hash,
    )


def create_session(
    conn: Connection[Any], user_id: UUID, token_hash: str, expires_at: datetime
) -> None:
    with conn.transaction():
        try:
            conn.execute(
                """
                INSERT INTO user_sessions \
                (user_id, token_hash, expires_at) \
                VALUES (%s, %s, %s)
                """,
                (user_id, token_hash, expires_at),
            )
        except UniqueViolation as exc:
            raise SessionAlreadyExistsError("Session already exists") from exc
