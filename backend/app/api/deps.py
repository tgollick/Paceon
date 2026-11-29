from collections.abc import Iterator
from typing import Annotated, Any, cast

from fastapi import Depends, HTTPException, Request
from psycopg import Connection
from psycopg_pool import ConnectionPool, PoolTimeout


def get_db_conn(request: Request) -> Iterator[Connection[Any]]:
    pool = cast(ConnectionPool, request.app.state.db_pool)

    try:
        with pool.connection() as conn:
            yield conn
    except PoolTimeout as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc


DbConn = Annotated[Connection[Any], Depends(get_db_conn)]
