-- Preserve evidence-based review-priority results and optional Tesoro warnings
-- without presenting either as a calibrated risk probability or effort estimate.
CREATE TABLE file_risk_bundles (
    bundle_id           TEXT PRIMARY KEY CHECK (bundle_id ~ '^[0-9a-f]{64}$'),
    schema_version      TEXT NOT NULL CHECK (schema_version = 'file-risk.v1'),
    heuristic_version   TEXT NOT NULL,
    source              JSONB NOT NULL,
    model               JSONB NOT NULL,
    file_count          INTEGER NOT NULL CHECK (file_count >= 0),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE analysis_file_risk_runs (
    analysis_id         BIGINT PRIMARY KEY REFERENCES analyses(analysis_id) ON DELETE CASCADE,
    bundle_id           TEXT NOT NULL REFERENCES file_risk_bundles(bundle_id),
    file_count          INTEGER NOT NULL CHECK (file_count >= 0),
    calculated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE analysis_file_risk (
    analysis_id         BIGINT NOT NULL,
    analysis_file_id    BIGINT NOT NULL,
    bundle_id           TEXT NOT NULL REFERENCES file_risk_bundles(bundle_id) ON DELETE CASCADE,
    priority_level      TEXT CHECK (priority_level IN ('Low','Medium','High','Unknown')),
    priority_status     TEXT NOT NULL,
    evidence_status     TEXT NOT NULL,
    model_status        TEXT NOT NULL,
    result              JSONB NOT NULL,
    calculated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (analysis_id, analysis_file_id),
    CONSTRAINT fk_file_risk_file FOREIGN KEY (analysis_file_id, analysis_id)
        REFERENCES analysis_files(file_id, analysis_id) ON DELETE CASCADE
);

CREATE INDEX idx_analysis_file_risk_bundle ON analysis_file_risk(bundle_id);
