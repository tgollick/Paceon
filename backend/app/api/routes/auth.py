from typing import cast
from fastapi import APIRouter, Cookie, HTTPException
from pydantic import EmailStr
from app.api.deps import CurrentAthleteId, DbConn
from app.repositories.auth import AuthAthlete, AuthUser


router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register")
def register_user(conn: DbConn, email: str, password: str) -> AuthUser:

@router.post("/login")
def login_user(conn: DbConn, email: str, password_str) -> LoginPayload:

@router.post("/logout")
def logout_user(conn: DbConn, cookie) -> LogoutPayload:

@router.get("/me")
def get_me(conn: DbConn, currentAthlete: CurrentAthleteId) -> AuthAthlete:

