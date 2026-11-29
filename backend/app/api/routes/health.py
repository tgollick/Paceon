import psycopg
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.api.deps import DbConn


class HealthResponse(BaseModel):
    status: str
    database: str


router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(conn: DbConn) -> HealthResponse:
    try:
        conn.execute("SELECT 1").fetchone()
    except psycopg.Error as exc:
        raise HTTPException(503, detail="Database health check failed") from exc

    return HealthResponse(status="ok", database="connected")
