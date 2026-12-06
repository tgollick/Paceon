from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.deps import CurrentAthleteId, DbConn
from app.repositories.athletes import (
    AthleteConstraintError,
    AthleteNotFound,
    AthleteProfile,
    get_athlete_profile,
    update_athlete_profile,
)


class PatchAthleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    vdot: float | None = Field(default=None, ge=20.0, le=90.0)
    threshold_pace_s_km: int | None = Field(default=None, ge=120, le=900)
    max_hr: int | None = Field(default=None, ge=100, le=230)
    lthr: int | None = Field(default=None, ge=80, le=220)
    resting_hr: int | None = Field(default=None, ge=20, le=120)
    weekly_days: int | None = Field(default=None, ge=3, le=6)
    preferred_units: Literal["km", "mi"] | None = None

    @model_validator(mode="after")
    def reject_null_on_required_fields(self) -> Self:
        for field_name in ("weekly_days", "preferred_units"):
            if (
                field_name in self.model_fields_set
                and getattr(self, field_name) is None
            ):
                raise ValueError(f"{field_name} cannot be null")
        return self


class AthleteResponse(BaseModel):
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


router = APIRouter(prefix="/athletes", tags=["athlete"])


@router.get("/me")
def get_athlete(conn: DbConn, athlete_id: CurrentAthleteId) -> AthleteResponse:

    try:
        athlete = get_athlete_profile(conn, athlete_id)
    except AthleteNotFound as anf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Athlete cannot be found"
        ) from anf

    return _athlete_profile_object_conversion(athlete)


@router.patch("/me")
def update_athlete(
    conn: DbConn, request: PatchAthleteRequest, athlete_id: CurrentAthleteId
) -> AthleteResponse:
    updates = request.model_dump(exclude_unset=True)

    try:
        athlete = update_athlete_profile(conn, athlete_id, updates)
    except AthleteNotFound as anf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Athlete cannot be found"
        ) from anf
    except AthleteConstraintError as ace:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(ace),
        ) from ace

    return _athlete_profile_object_conversion(athlete)


def _athlete_profile_object_conversion(athlete: AthleteProfile) -> AthleteResponse:
    return AthleteResponse(
        athlete_id=athlete.athlete_id,
        user_id=athlete.user_id,
        display_name=athlete.display_name,
        vdot=athlete.vdot,
        threshold_pace_s_km=athlete.threshold_pace_s_km,
        max_hr=athlete.max_hr,
        lthr=athlete.lthr,
        resting_hr=athlete.resting_hr,
        weekly_days=athlete.weekly_days,
        preferred_units=athlete.preferred_units,
        created_at=athlete.created_at,
        updated_at=athlete.updated_at,
    )
