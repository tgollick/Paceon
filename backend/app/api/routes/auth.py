from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response, status
from psycopg import Connection
from pydantic import BaseModel, EmailStr, Field

from app.api.deps import SESSION_COOKIE_NAME, CurrentAthleteId, DbConn
from app.core.config import get_settings
from app.core.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password_hash,
)
from app.repositories.auth import (
    EmailAlreadyExistsError,
    NoAthleteFoundError,
    create_session,
    create_user_with_athlete,
    delete_session_by_hash,
    get_athlete_by_id,
    get_user_by_email,
)

SESSION_TTL = timedelta(days=7)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AuthResponse(BaseModel):
    user_id: UUID
    athlete_id: UUID
    email: str


class MeResponse(BaseModel):
    user_id: UUID
    athlete_id: UUID
    display_name: str | None
    weekly_days: int
    preferred_units: str


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest, response: Response, conn: DbConn
) -> AuthResponse:
    password_hash = hash_password(payload.password)

    with conn.transaction():
        try:
            user = create_user_with_athlete(
                conn=conn,
                email=payload.email,
                password_hash=password_hash,
            )
        except EmailAlreadyExistsError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already registered",
            ) from exc

        _issue_session(conn, response, user.user_id, user.athlete_id)

    return AuthResponse(
        user_id=user.user_id,
        athlete_id=user.athlete_id,
        email=user.email,
    )


@router.post("/login")
def login(payload: LoginRequest, response: Response, conn: DbConn) -> AuthResponse:
    user = get_user_by_email(conn, payload.email)

    if (
        user is None
        or not user.is_active
        or not verify_password_hash(user.password_hash, payload.password)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )

    _issue_session(conn, response, user.user_id, user.athlete_id)

    return AuthResponse(
        user_id=user.user_id,
        athlete_id=user.athlete_id,
        email=user.email,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, conn: DbConn) -> None:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)

    if raw_token:
        delete_session_by_hash(conn, hash_session_token(raw_token))

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=(get_settings().app_env == "production"),
    )

    return None


@router.get("/me")
def get_me(athlete_id: CurrentAthleteId, conn: DbConn) -> MeResponse:
    try:
        athlete = get_athlete_by_id(conn, athlete_id)
    except NoAthleteFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        ) from exc

    return MeResponse(
        user_id=athlete.user_id,
        athlete_id=athlete.athlete_id,
        display_name=athlete.display_name,
        weekly_days=athlete.weekly_days,
        preferred_units=athlete.preferred_units,
    )


def _issue_session(
    conn: Connection[Any], response: Response, user_id: UUID, athlete_id: UUID
) -> None:
    raw_token = generate_session_token()

    token_hash = hash_session_token(raw_token)

    expires_at = datetime.now(UTC) + SESSION_TTL

    create_session(conn, user_id, athlete_id, token_hash, expires_at)

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=(get_settings().app_env == "production"),
        path="/",
        max_age=int(SESSION_TTL.total_seconds()),
    )
