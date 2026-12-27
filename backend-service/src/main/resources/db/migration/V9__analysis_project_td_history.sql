-- One pinned, comparable series per analysis. A missing origin stays unknown.
CREATE TABLE analysis_project_td_history (
    analysis_id BIGINT NOT NULL REFERENCES analyses (analysis_id) ON DELETE CASCADE,
    revision TEXT NOT NULL CHECK (revision ~ '^[0-9a-f]{40}$'),
    revision_index INTEGER NOT NULL CHECK (revision_index >= 0),
    sampled_week DATE NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT statement_timestamp(),
    domain_id TEXT NOT NULL,
    maintainability BIGINT CHECK (maintainability >= 0),
    reliability BIGINT CHECK (reliability >= 0),
    security BIGINT CHECK (security >= 0),
    PRIMARY KEY (analysis_id, revision),
    UNIQUE (analysis_id, revision_index),
    UNIQUE (analysis_id, observed_at)
);
