from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from psycopg import Connection
from psycopg.errors import UniqueViolation


@dataclass(frozen=True)
class AuthUser:
    user_id: UUID
    athlete_id: UUID
    email: str
    password_hash: str
    is_active: bool


@dataclass(frozen=True)
class AuthAthlete:
    user_id: UUID
    athlete_id: UUID
    email: str
    display_name: str
    weekly_days: int
    preferred_units: str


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
        is_active=True,
    )


def get_user_by_email(conn: Connection[Any], email: str) -> AuthUser | None:
    user_row = conn.execute(
        """
        SELECT u.id, a.id, u.email, u.password_hash, u.is_active
        FROM users u
        LEFT JOIN athletes a ON a.user_id = u.id
        WHERE LOWER(u.email) = LOWER(%s)
        """,
        (email.strip(),),
    ).fetchone()

    if user_row is None:
        return None

    if user_row[1] is None:
        raise NoAthleteFoundError("No athlete found for user id")

    user_id, athlete_id, email, password_hash, is_active = user_row

    return AuthUser(
        user_id=user_id,
        athlete_id=athlete_id,
        email=email,
        password_hash=password_hash,
        is_active=is_active,
    )


def create_session(
    conn: Connection[Any],
    user_id: UUID,
    athlete_id: UUID,
    token_hash: str,
    expires_at: datetime,
) -> None:
    with conn.transaction():
        try:
            conn.execute(
                """
                INSERT INTO user_sessions
                (user_id, athlete_id, token_hash, expires_at)
                VALUES (%s, %s, %s, %s)
                """,
                (user_id, athlete_id, token_hash, expires_at),
            )
            conn.execute(
                """
                UPDATE u.last_login_at FROM users u
                WHERE u.id = %s
                """,
                (user_id,),
            )
        except UniqueViolation as exc:
            raise SessionAlreadyExistsError("Session already exists") from exc


def get_athlete_by_session_hash(conn: Connection[Any], token_hash: str) -> UUID | None:
    row = conn.execute(
        """
        SELECT u.athlete_id FROM user_sessions u
        WHERE u.token_hash = %s
        AND u.expires_at > NOW()
        """,
        (token_hash,),
    ).fetchone()

    if row is None:
        return None

    return cast(UUID, row[0])


def delete_session_by_hash(conn: Connection[Any], token_hash: str) -> None:
    with conn.transaction():
        conn.execute(
            """
            DELETE FROM user_sessions u
            WHERE u.token_hash = %s
            """,
            (token_hash,),
        )


def get_athlete_by_id(conn: Connection[Any], athlete_id: UUID) -> AuthAthlete:
    row = conn.execute(
        """
        SELECT
        a.user_id, a.id, a.email, a.display_name, a.weekly_days, a.preferred_units
        FROM athletes a
        WHERE a.id = %s
        """,
        (athlete_id,),
    ).fetchone()

    if row is None:
        raise NoAthleteFoundError("An athlete cannot be found under this ID")

    user_id, athlete_id, email, display_name, weekly_days, preferred_units = row[0]

    return AuthAthlete(
        user_id=user_id,
        athlete_id=athlete_id,
        email=email,
        display_name=display_name,
        weekly_days=weekly_days,
        preferred_units=preferred_units,
    )
