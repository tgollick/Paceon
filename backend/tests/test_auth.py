from typing import Any

import pytest
from fastapi.testclient import TestClient
from psycopg import Connection

from app.api.deps import SESSION_COOKIE_NAME
from app.core.security import hash_session_token

pytestmark = pytest.mark.integration


def _register_user(
    client: TestClient,
    email: str = "runner@example.com",
    password: str = "supersecret123",
) -> dict[str, Any]:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": password},
    )

    assert response.status_code == 201
    data: dict[str, Any] = response.json()
    return data


def test_register_sets_httponly_cookie_hashes_token_and_authenticates_me(
    client: TestClient,
    db_conn: Connection[Any],
) -> None:
    """
    Register user and test response status and data is correct and that
    cookies are set correctly for test env
    """
    reg_response = client.post(
        "/auth/register",
        json={"email": "runner@example.com", "password": "supersecret123"},
    )

    assert reg_response.status_code == 201
    reg_data: dict[str, Any] = reg_response.json()
    assert reg_data["email"] == "runner@example.com"

    set_cookie = reg_response.headers["set-cookie"].lower()
    assert f"{SESSION_COOKIE_NAME.lower()}=" in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "path=/" in set_cookie
    assert "secure" not in set_cookie

    """
    Ensure that the token stored in the user_sessions is the SHA 256 and not raw token
    """
    raw_token = client.cookies.get(SESSION_COOKIE_NAME)
    assert raw_token is not None
    expected_hash = hash_session_token(raw_token)

    hashed_row = db_conn.execute(
        "SELECT athlete_id FROM user_sessions WHERE token_hash = %s",
        (expected_hash,),
    ).fetchone()

    raw_row = db_conn.execute(
        "SELECT athlete_id from user_sessions WHERE token_hash = %s",
        (raw_token,),
    ).fetchone()

    assert hashed_row is not None
    assert raw_row is None
    assert str(hashed_row[0]) == reg_data["athlete_id"]

    """
    Test the valid cookies stored authenticate the /auth/me endpoint
    """
    me_response = client.get("/auth/me")
    assert me_response.status_code == 200
    me_data: dict[str, Any] = me_response.json()
    assert me_data["user_id"] == reg_data["user_id"]
    assert me_data["athlete_id"] == reg_data["athlete_id"]
    assert me_data["display_name"] is None
    assert me_data["weekly_days"] == 3
    assert me_data["preferred_units"] == "km"


def test_register_duplicate_email_case_insensitive_returns_409(
    client: TestClient,
) -> None:
    _register_user(client, "runner@example.com", "supersecret123")

    dup_response = client.post(
        "/auth/register",
        json={"email": "RUNNER@Example.com", "password": "wrongpassword123"},
    )

    assert dup_response.status_code == 409


def test_login_success_sets_cookie_and_updated_last_login_at(
    client: TestClient,
    db_conn: Connection[Any],
) -> None:
    """
    Register user to setup cookie and last_login_at checks
    Set the last_login_at to null to verify check later on
    """
    reg_data = _register_user(client)
    client.cookies.clear()

    with db_conn.transaction():
        db_conn.execute(
            "UPDATE users SET last_login_at = NULL WHERE id = %s",
            (reg_data["user_id"],),
        )

    """
    Login and assert a valid response with the correct athlete_id
    and that the updated cookie values allow access to the /me endpoint
    """
    login_response = client.post(
        "/auth/login",
        json={"email": "runner@example.com", "password": "supersecret123"},
    )

    assert login_response.status_code == 200
    assert login_response.json()["athlete_id"] == reg_data["athlete_id"]
    assert client.get("/auth/me").status_code == 200

    """
    Assert that the login_login_at is found and is not null
    from the previous definition
    """
    row = db_conn.execute(
        "SELECT last_login_at FROM users WHERE id = %s",
        (reg_data["user_id"],),
    ).fetchone()

    assert row is not None
    assert row[0] is not None


def test_login_rejects_unknown_email_wrong_password_and_inactive_user_uniformly(
    client: TestClient,
    db_conn: Connection[Any],
) -> None:
    """
    Create user and clear cookies
    """
    reg_data = _register_user(client)
    client.cookies.clear()

    """
    Run all invalid post's all expected to have 401 and no detail in response
    """
    unknown_response = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "supersecret123"},
    )
    wrong_pw_response = client.post(
        "/auth/login",
        json={"email": "runner@example.com", "password": "wrongpassword123"},
    )

    with db_conn.transaction():
        db_conn.execute(
            "UPDATE users SET is_active = FALSE WHERE id = %s",
            (reg_data["user_id"],),
        )

    inactive_response = client.post(
        "/auth/login",
        json={"email": "runner@example.com", "password": "supersecret123"},
    )

    """
    Validate that status code is 401 and that all detail found in json are equal
    """
    for response in (unknown_response, wrong_pw_response, inactive_response):
        assert response.status_code == 401

    assert (
        unknown_response.json()["detail"]
        == wrong_pw_response.json()["detail"]
        == inactive_response.json()["detail"]
    )


def test_logout_revokes_session_in_db_and_blocks_cookie_replay(
    client: TestClient,
) -> None:
    _register_user(client)
    saved_token = client.cookies.get(SESSION_COOKIE_NAME)
    assert saved_token is not None

    """
    Trigger logout to hopefully clear cookies and invalidate session
    """
    logout_response = client.post("/auth/logout")

    """
    Assert that once we hit the logout route that the
    status code is valid and that the /auth/me route
    returns 401 to represent the now invalid session cookie
    """
    assert logout_response.status_code == 204
    assert logout_response.content == b""
    assert client.get("/auth/me").status_code == 401

    client.cookies.set(SESSION_COOKIE_NAME, saved_token)
    assert client.get("/auth/me").status_code == 401


def test_logout_without_cookie_is_idempotent(client: TestClient) -> None:
    response = client.post("/auth/logout")

    assert response.status_code == 204
    assert response.content == b""


def test_me_without_cookie_returns_401(client: TestClient) -> None:
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_expired_session_is_rejected(
    client: TestClient,
    db_conn: Connection[Any],
) -> None:
    _register_user(client)
    raw_token = client.cookies.get(SESSION_COOKIE_NAME)
    assert raw_token is not None

    """
    Modify the session made in the DB to be expired
    """
    with db_conn.transaction():
        db_conn.execute(
            """
            UPDATE user_sessions
            SET created_at = NOW() - INTERVAL '2 hours',
            expires_at = NOW() - INTERVAL '1 hour'
            WHERE token_hash = %s
            """,
            (hash_session_token(raw_token),),
        )

    assert client.get("/auth/me").status_code == 401
