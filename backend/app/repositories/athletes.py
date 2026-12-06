from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.errors import CheckViolation

_MUTABLE_COLUMNS: frozenset[str] = frozenset(
    {
        "display_name",
        "vdot",
        "threshold_pace_s_km",
        "max_hr",
        "lthr",
        "resting_hr",
        "weekly_days",
        "preferred_units",
    }
)


@dataclass(frozen=True)
class AthleteProfile:
    athlete_id: UUID
    user_id: UUID
    display_name: str | None
    vdot: float | None
    threshold_pace_s_km: int | None
    max_hr: int | None
    lthr: int | None
    resting_hr: int | None
    weekly_days: int
    preferred_units: str
    created_at: datetime
    updated_at: datetime


class AthleteNotFound(Exception):
    pass


class AthleteConstraintError(Exception):
    pass


def _row_to_athlete_profile(row: tuple[Any, ...]) -> AthleteProfile:
    (
        athlete_id,
        user_id,
        display_name,
        vdot,
        threshold_pace_s_km,
        max_hr,
        lthr,
        resting_hr,
        weekly_days,
        preferred_units,
        created_at,
        updated_at,
    ) = row

    return AthleteProfile(
        athlete_id=athlete_id,
        user_id=user_id,
        display_name=display_name,
        vdot=vdot,
        threshold_pace_s_km=threshold_pace_s_km,
        max_hr=max_hr,
        lthr=lthr,
        resting_hr=resting_hr,
        weekly_days=weekly_days,
        preferred_units=preferred_units,
        created_at=created_at,
        updated_at=updated_at,
    )


def get_athlete_profile(conn: Connection[Any], athlete_id: UUID) -> AthleteProfile:
    row = conn.execute(
        """
        SELECT id, user_id, display_name, vdot, threshold_pace_s_km, max_hr,
        lthr, resting_hr, weekly_days, preferred_units, created_at, updated_at
        FROM athletes
        WHERE id = %s
        """,
        (athlete_id,),
    ).fetchone()

    if row is None:
        raise AthleteNotFound("Athlete cannot be found")

    return _row_to_athlete_profile(row)


def update_athlete_profile(
    conn: Connection[Any], athlete_id: UUID, updates: dict[str, Any]
) -> AthleteProfile:
    if not updates:
        return get_athlete_profile(conn, athlete_id)

    invalid = set(updates) - _MUTABLE_COLUMNS
    if invalid:
        raise ValueError(f"Cannot update columns: {sorted(invalid)}")

    assignments = [
        sql.SQL("{} = {}").format(sql.Identifier(col), sql.Placeholder(col))
        for col in updates
    ]

    query = sql.SQL(
        """
        UPDATE athletes SET {fields}, updated_at = NOW() WHERE id = {athlete_id}
        RETURNING id, user_id, display_name, vdot, threshold_pace_s_km, max_hr,
        lthr, resting_hr, weekly_days, preferred_units, created_at, updated_at
        """
    ).format(
        fields=sql.SQL(", ").join(assignments), athlete_id=sql.Placeholder("athlete_id")
    )

    params: dict[str, Any] = {**updates, "athlete_id": athlete_id}

    try:
        with conn.transaction():
            row = conn.execute(query, params).fetchone()
    except CheckViolation as exc:
        raise AthleteConstraintError(
            "Athlete profile values violate physiological constraints"
        ) from exc

    if row is None:
        raise AthleteNotFound("Athlete cannot be found.")

    return _row_to_athlete_profile(row)
