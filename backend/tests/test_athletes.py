from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.integration


def _register_user(
    client: TestClient,
    email: str = "runner@example.com",
    password: str = "supersecret123",
) -> None:
    reg_response = client.post(
        "/auth/register",
        json={"email": email, "password": password},
    )

    assert reg_response.status_code == 201
    assert reg_response.json()["email"] == email


def test_unauthenticated_get_and_patch(client: TestClient) -> None:
    get_response = client.get("/athletes/me")

    assert get_response.status_code == 401

    patch_response = client.patch(
        "/athletes/me",
        json={"weekly_days": 5},
    )

    assert patch_response.status_code == 401


def test_athlete_defaults(client: TestClient) -> None:
    _register_user(client)

    get_response = client.get("/athletes/me")

    assert get_response.status_code == 200

    data: dict[str, Any] = get_response.json()

    assert data["weekly_days"] == 3
    assert data["preferred_units"] == "km"
    assert data["display_name"] is None
    assert data["vdot"] is None
    assert data["max_hr"] is None


def test_sequential_partial_patch(client: TestClient) -> None:
    _register_user(client)

    initial_patch_response = client.patch(
        "/athletes/me", json={"display_name": "David Benson", "max_hr": 180}
    )

    assert initial_patch_response.status_code == 200

    additional_patch_response = client.patch(
        "/athletes/me",
        json={"lthr": 120, "weekly_days": 5},
    )

    assert additional_patch_response.status_code == 200

    initial_data: dict[str, Any] = initial_patch_response.json()
    additional_data: dict[str, Any] = additional_patch_response.json()

    assert additional_data["display_name"] == "David Benson"
    assert additional_data["max_hr"] == 180
    assert additional_data["lthr"] == 120
    assert additional_data["weekly_days"] == 5
    assert datetime.fromisoformat(
        additional_data["updated_at"]
    ) >= datetime.fromisoformat(initial_data["updated_at"])


def test_clearing_nullable_field(client: TestClient) -> None:
    _register_user(client)

    set_response = client.patch("/athletes/me", json={"display_name": "Alex Runner"})
    assert set_response.status_code == 200
    assert set_response.json()["display_name"] == "Alex Runner"

    clear_response = client.patch("/athletes/me", json={"display_name": None})
    assert clear_response.status_code == 200
    assert clear_response.json()["display_name"] is None


def test_reject_non_nullable_fields(client: TestClient) -> None:
    _register_user(client)

    null_weekly_response = client.patch(
        "/athletes/me",
        json={"weekly_days": None},
    )

    assert null_weekly_response.status_code == 422

    null_preferred_units_response = client.patch(
        "/athletes/me",
        json={"preferred_units": None},
    )

    assert null_preferred_units_response.status_code == 422


def test_unknown_key_and_empty_payload(client: TestClient) -> None:
    _register_user(client)

    before_response = client.get("/athletes/me")

    invalid_hr_response = client.patch(
        "/athletes/me",
        json={"max_heart_rate": 190},
    )

    assert invalid_hr_response.status_code == 422

    null_payload_response = client.patch("/athletes/me", json={})

    assert null_payload_response.status_code == 200
    assert (
        null_payload_response.json()["updated_at"]
        == before_response.json()["updated_at"]
    )


def test_cross_field_constraints_over_two_requests(client: TestClient) -> None:
    _register_user(client)

    max_hr_response = client.patch(
        "/athletes/me",
        json={"max_hr": 185},
    )

    assert max_hr_response.status_code == 200
    assert max_hr_response.json()["max_hr"] == 185

    lthr_invalid_response = client.patch(
        "/athletes/me",
        json={"lthr": 190},
    )

    assert lthr_invalid_response.status_code == 422

    athlete_response = client.get("/athletes/me")

    assert athlete_response.status_code == 200
    assert athlete_response.json()["lthr"] is None
