-- Extend the existing per-file forecast table to support timed predictions.
-- Legacy predictions keep their null horizon and original uniqueness semantics.
ALTER TABLE td_forecasts
    ADD COLUMN horizon_unit TEXT CHECK (horizon_unit IN ('revision_step', 'elapsed_day')),
    ADD COLUMN horizon INTEGER CHECK (horizon > 0),
    ADD COLUMN endpoint_revision_index INTEGER CHECK (endpoint_revision_index >= 0),
    ADD COLUMN endpoint_utc TIMESTAMPTZ,
    ADD COLUMN origin_stock_minutes NUMERIC CHECK (origin_stock_minutes >= 0),
    ADD COLUMN predicted_change_minutes NUMERIC,
    ADD COLUMN forecast_status TEXT CHECK (forecast_status IN ('AVAILABLE', 'UNAVAILABLE')),
    ADD COLUMN unavailable_reason TEXT,
    ADD CONSTRAINT chk_file_td_forecast_horizon CHECK (
        (horizon_unit IS NULL AND horizon IS NULL)
        OR (horizon_unit IS NOT NULL AND horizon IS NOT NULL)
    ),
    DROP CONSTRAINT uq_forecast,
    ADD CONSTRAINT uq_forecast UNIQUE NULLS NOT DISTINCT
        (analysis_id, analysis_file_id, ai_model_version, horizon_unit, horizon);

-- Existing analyses already have a measured file snapshot and forecast clock.
-- Use the newest repository forecast per horizon to populate their file baselines.
WITH horizons AS (
    SELECT DISTINCT ON (analysis_id, horizon_unit, horizon)
           analysis_id, horizon_unit, horizon, endpoint_revision_index, endpoint_utc
    FROM repository_td_forecasts
    ORDER BY analysis_id, horizon_unit, horizon, generated_at DESC, repository_forecast_id DESC
)
INSERT INTO td_forecasts
    (analysis_id, analysis_file_id, ai_model_version, horizon_unit, horizon,
     endpoint_revision_index, endpoint_utc, origin_stock_minutes,
     predicted_td_minutes, predicted_change_minutes, forecast_status, unavailable_reason)
SELECT f.analysis_id, f.file_id, 'persistence-v1', h.horizon_unit, h.horizon,
       h.endpoint_revision_index, h.endpoint_utc,
       CASE WHEN s.total_principal >= 0 THEN s.total_principal END,
       CASE WHEN s.total_principal >= 0 THEN s.total_principal END,
       CASE WHEN s.total_principal >= 0 THEN 0 END,
       CASE WHEN s.total_principal >= 0 THEN 'AVAILABLE' ELSE 'UNAVAILABLE' END,
       CASE WHEN s.total_principal IS NULL THEN 'MISSING_FILE_TD_MEASUREMENT'
            WHEN s.total_principal < 0 THEN 'INVALID_FILE_TD_MEASUREMENT' END
FROM horizons h
JOIN analysis_files f ON f.analysis_id = h.analysis_id
LEFT JOIN file_sonar_metrics s ON s.analysis_file_id = f.file_id;
