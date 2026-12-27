-- A single native project series from the TD Mart run that supplied this analysis.
CREATE TABLE analysis_chronos_inputs (
    analysis_id BIGINT PRIMARY KEY REFERENCES analyses (analysis_id) ON DELETE CASCADE,
    observations JSONB NOT NULL CHECK (
        jsonb_typeof(observations) = 'array' AND jsonb_array_length(observations) <= 90
    ),
    available_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
