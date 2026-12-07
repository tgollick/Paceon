-- +goose Up
CREATE TABLE activities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  athlete_id UUID NOT NULL,
  source TEXT NOT NULL DEFAULT 'manual',
  sport_type TEXT NOT NULL DEFAULT 'run',
  strava_activity_id BIGINT,
  title TEXT,
  notes TEXT,
  rpe SMALLINT,
  elevation_gain_m DOUBLE PRECISION,
  total_distance_m DOUBLE PRECISION NOT NULL,
  avg_hr INTEGER,
  max_hr INTEGER,
  moving_time_s INTEGER NOT NULL,
  elapsed_time_s INTEGER NOT NULL,
  started_at TIMESTAMPTZ NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
   
  FOREIGN KEY(athlete_id) REFERENCES athletes(id)
    ON DELETE CASCADE,

  CONSTRAINT check_valid_rpe
    CHECK (rpe BETWEEN 1 AND 10),

  CONSTRAINT check_valid_source
    CHECK ((source = 'strava' AND strava_activity_id IS NOT NULL) OR (source = 'manual' AND strava_activity_id IS NULL)),

  CONSTRAINT check_valid_times
    CHECK (moving_time_s <= elapsed_time_s AND moving_time_s > 0 AND elapsed_time_s > 0),

  CONSTRAINT check_valid_distance
    CHECK (total_distance_m >= 0),

  CONSTRAINT check_valid_hr
    CHECK (
      (avg_hr IS NULL OR avg_hr BETWEEN 30 AND 250)
      AND (max_hr IS NULL OR max_hr BETWEEN 30 AND 250)
      AND (avg_hr IS NULL OR max_hr IS NULL OR avg_hr <= max_hr)
    ),

  CONSTRAINT check_empty_sport_type
    CHECK (btrim(sport_type) <> ''),

  CONSTRAINT check_valid_elevation
    CHECK (elevation_gain_m IS NULL OR elevation_gain_m >= 0)
);

CREATE INDEX recent_athlete_activities ON activities(athlete_id, started_at DESC, id DESC);
CREATE UNIQUE INDEX strava_activity_index ON activities(strava_activity_id) WHERE strava_activity_id IS NOT NULL;

-- +goose Down
DROP TABLE IF EXISTS activities;
