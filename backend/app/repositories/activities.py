from dataclasses import dataclass
from datetime import datetime
from typing import Any, Tuple
from uuid import UUID

from psycopg import Connection

from app.api.deps import DbConn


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

_SELECT_COLUMNS = (
        """
        id, athlete_id, source, sport_type, strava_activity_id, title, notes,
        rpe, elevation_gain_m, total_distance_m, avg_hr, max_hr, moving_time_s,
        elapsed_time_s, started_at, updated_at, created_at
        """
)

def _row_to_activity(row: Tuple[Any, ...]) -> Activity:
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

def create_manual_activity(conn: Connection[Any], activity: ManualActivityInputs) -> Activity:
    activity = conn.execute(
        """
        INSERT INTO activites source, sport_type, title, notes, rpe, elevation_gain_m,
        total_distance_m, avg_hr, max_hr, moving_time_s, elapsed_time_s, started_at
        VALUES(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING %s
        """,
        (
            "manual", activity.sport_type, activity.title, activity.notes,
            activity.rpe, activity.elevation_gain_m, activity.total_distance_m,
            activity.avg_hr, activity.max_hr, activity.moving_time_s,
            activity.elapsed_time_s, activity.started_at, _SELECT_COLUMNS
        )
    ).fetchone()

"""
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
"""

def get_activity(conn: DbConn, activity_id: UUID) -> Activity:

def list_activities(conn: DbConn, athlete_id: UUID) -> []Activity:

def delete_activity(conn: DbConn) -> None:

