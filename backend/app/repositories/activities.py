from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection, sql
from psycopg.errors import CheckViolation


class NoActivityFound(Exception):
    pass


class ActivityConstraintError(Exception):
    pass


@dataclass(frozen=True)
class Activity:
    id: UUID
    athlete_id: UUID
    source: str
    sport_type: str
    strava_activity_id: int
    title: str
    notes: str
    rpe: int
    elevation_gain_m: float
    total_distance_m: float
    avg_hr: int
    max_hr: int
    moving_time_s: int
    elapsed_time_s: int
    started_at: datetime
    updated_at: datetime
    created_at: datetime


@dataclass(frozen=True)
class ManualActivityInputs:
    sport_type: str
    title: str
    notes: str
    rpe: int
    elevation_gain_m: float
    total_distance_m: float
    avg_hr: int
    max_hr: int
    moving_time_s: int
    elapsed_time_s: int
    started_at: datetime


_RETURNING_COLUMNS: tuple[str, ...] = (
    "id",
    "athlete_id",
    "source",
    "sport_type",
    "strava_activity_id",
    "title",
    "notes",
    "rpe",
    "elevation_gain_m",
    "total_distance_m",
    "avg_hr",
    "max_hr",
    "moving_time_s",
    "elapsed_time_s",
    "started_at",
    "updated_at",
    "created_at",
)

_RETURNING_COLUMNS_SQL = sql.SQL(", ").join(
    sql.Identifier(col) for col in _RETURNING_COLUMNS
)


def _row_to_activity(row: tuple[Any, ...]) -> Activity:
    (
        id,
        athlete_id,
        source,
        sport_type,
        strava_activity_id,
        title,
        notes,
        rpe,
        elevation_gain_m,
        total_distance_m,
        avg_hr,
        max_hr,
        moving_time_s,
        elapsed_time_s,
        started_at,
        updated_at,
        created_at,
    ) = row

    return Activity(
        id=id,
        athlete_id=athlete_id,
        source=source,
        sport_type=sport_type,
        strava_activity_id=strava_activity_id,
        title=title,
        notes=notes,
        rpe=rpe,
        elevation_gain_m=elevation_gain_m,
        total_distance_m=total_distance_m,
        avg_hr=avg_hr,
        max_hr=max_hr,
        moving_time_s=moving_time_s,
        elapsed_time_s=elapsed_time_s,
        started_at=started_at,
        updated_at=updated_at,
        created_at=created_at,
    )


def create_manual_activity(
    conn: Connection[Any], athlete_id: UUID, activity: ManualActivityInputs
) -> Activity:
    params: dict[str, Any] = {
        **asdict(activity),
        "athlete_id": athlete_id,
        "source": "manual",
    }

    insert_columns = sql.SQL(", ").join(sql.Identifier(key) for key in params)
    placeholder_values = sql.SQL(", ").join(sql.Placeholder(key) for key in params)

    query = sql.SQL(
        """
        INSERT INTO activities ({insert_columns})
        VALUES({placeholder_values})
        RETURNING {returning_columns}
        """
    ).format(
        insert_columns=insert_columns,
        placeholder_values=placeholder_values,
        returning_columns=_RETURNING_COLUMNS_SQL,
    )

    try:
        with conn.transaction():
            activity_row = conn.execute(query, params).fetchone()
    except CheckViolation as exc:
        raise ActivityConstraintError(
            "Activity values violate physiological constraints"
        ) from exc

    if activity_row is None:
        raise RuntimeError("Insert did not return an activity row")

    return _row_to_activity(activity_row)


def get_activity(conn: Connection[Any], activity_id: UUID) -> Activity:
    query = sql.SQL(
        """
        SELECT {returning_rows}
        FROM activities
        WHERE id = {activity_id}
        """
    ).format(
        returning_rows=_RETURNING_COLUMNS_SQL,
        activity_id=sql.Placeholder("activity_id"),
    )

    params: dict[str, Any] = {
        "activity_id": activity_id,
    }

    activity_row = conn.execute(query, params).fetchone()

    if activity_row is None:
        raise NoActivityFound("Cannot find activity")

    return _row_to_activity(activity_row)


def list_activities(conn: Connection[Any], athlete_id: UUID) -> list[Activity]:
    query = sql.SQL(
        """
        SELECT {returning_columns}
        FROM activities
        WHERE athlete_id = {athlete_id}
        ORDER BY created_at DESC
        """
    ).format(
        returning_columns=_RETURNING_COLUMNS_SQL,
        athlete_id=sql.Placeholder("athlete_id"),
    )

    params: dict[str, Any] = {
        "athlete_id": athlete_id,
    }

    activity_rows = conn.execute(query, params).fetchmany(10)

    if len(activity_rows) == 0:
        raise NoActivityFound("No activities found!")

    activities_array: list[Activity] = []

    for row in activity_rows:
        activities_array.append(_row_to_activity(row))

    return activities_array


def delete_activity(conn: Connection[Any], activity_id: UUID, athlete_id: UUID) -> None:
    with conn.transaction():
        if (
            conn.execute(
                """
            DELETE from activities
            WHERE id = %s
            """,
                (activity_id,),
            ).rowcount
        ) == 0:
            raise NoActivityFound("Cannot find activity to delete")
