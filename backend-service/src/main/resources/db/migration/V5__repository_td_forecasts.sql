-- Repository-level persistence forecasts. These are distinct from per-file
-- Chronos predictions in td_forecasts and retain the exact horizon/origin.
CREATE TABLE repository_td_forecasts (
    repository_forecast_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    analysis_id            BIGINT NOT NULL,
    repository_id          BIGINT NOT NULL,
    bundle_id              TEXT NOT NULL CHECK (bundle_id ~ '^[0-9a-f]{64}$'),
    forecast_key           TEXT NOT NULL CHECK (forecast_key ~ '^[0-9a-f]{64}$'),
    model_version           TEXT NOT NULL,
    target                  TEXT NOT NULL,
    origin_revision         TEXT NOT NULL CHECK (origin_revision ~ '^([0-9a-f]{40}|[0-9a-f]{64})$'),
    origin_utc              TIMESTAMPTZ NOT NULL,
    origin_revision_index   INTEGER NOT NULL CHECK (origin_revision_index >= 0),
    horizon_unit            TEXT NOT NULL CHECK (horizon_unit IN ('revision_step','elapsed_day')),
    horizon                 INTEGER NOT NULL CHECK (horizon > 0),
    endpoint_revision_index INTEGER,
    endpoint_utc            TIMESTAMPTZ,
    origin_stock_minutes    NUMERIC CHECK (origin_stock_minutes >= 0),
    predicted_td_minutes    NUMERIC CHECK (predicted_td_minutes >= 0),
    predicted_change_minutes NUMERIC,
    interval_lower          NUMERIC CHECK (interval_lower >= 0),
    interval_upper          NUMERIC CHECK (interval_upper >= 0),
    forecast_status         TEXT NOT NULL CHECK (forecast_status IN ('AVAILABLE','UNAVAILABLE')),
    unavailable_reason      TEXT,
    result                  JSONB NOT NULL,
    generated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_repository_td_forecast UNIQUE (analysis_id, forecast_key),
    CONSTRAINT fk_repository_td_forecast_analysis_repo
        FOREIGN KEY (analysis_id, repository_id)
        REFERENCES analyses (analysis_id, repository_id) ON DELETE CASCADE,
    CONSTRAINT chk_td_forecast_interval CHECK (
        interval_lower IS NULL OR interval_upper IS NULL OR interval_lower <= interval_upper
    )
);

CREATE INDEX idx_repository_td_forecasts_analysis
    ON repository_td_forecasts (analysis_id, horizon_unit, horizon);
