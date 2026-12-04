from collections.abc import Iterator
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from psycopg import Connection
from psycopg_pool import ConnectionPool, PoolTimeout

from app.repositories.auth import get_athlete_by_session_hash

from ..core.security import hash_session_token

SESSION_COOKIE_NAME = "paceon_session"


def get_db_conn(request: Request) -> Iterator[Connection[Any]]:
    pool = cast(ConnectionPool, request.app.state.db_pool)

    try:
        with pool.connection() as conn:
            yield conn
    except PoolTimeout as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc


DbConn = Annotated[Connection[Any], Depends(get_db_conn)]


def require_athlete_id(request: Request, conn: DbConn) -> UUID:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)

    if raw_token is None or raw_token == "":
        raise HTTPException(status_code=401, detail="Not authenticated.")

    hashed_token = hash_session_token(raw_token)

    athlete_id = get_athlete_by_session_hash(conn, hashed_token)

    if athlete_id is None:
        raise HTTPException(status_code=401)

    return athlete_id


CurrentAthleteId = Annotated[UUID, Depends(require_athlete_id)]
