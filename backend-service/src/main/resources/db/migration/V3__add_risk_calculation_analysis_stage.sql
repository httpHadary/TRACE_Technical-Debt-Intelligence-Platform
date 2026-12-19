-- PostgreSQL cannot reorder existing enum labels. Recreate the type so both existing
-- databases and fresh installs get the API's intended stage order.
CREATE TYPE enum_analysis_stages_v3 AS ENUM (
    'REPO_MINING',
    'DATA_GATHERING',
    'DATA_PREPROCESSING',
    'SATD_DETECTION',
    'DEPENDENCY_GRAPH_GENERATION',
    'RISK_CALCULATION',
    'TD_PREDICTION',
    'ARCHITECTURE_ANALYSIS',
    'FINAL_ASSESSMENT'
);

ALTER TABLE analyses
    ALTER COLUMN current_stage TYPE enum_analysis_stages_v3
    USING current_stage::text::enum_analysis_stages_v3;

ALTER TABLE analysis_stages
    ALTER COLUMN stage TYPE enum_analysis_stages_v3
    USING stage::text::enum_analysis_stages_v3;

DROP TYPE enum_analysis_stages;
ALTER TYPE enum_analysis_stages_v3 RENAME TO enum_analysis_stages;

-- Existing analyses did not run this phase. Expose it as skipped on terminal
-- analyses, and pending on analyses that may still be in progress.
INSERT INTO analysis_stages (analysis_id, stage, status, finished_at, error_message)
SELECT analysis_id,
       'RISK_CALCULATION'::enum_analysis_stages,
       CASE WHEN status IN ('QUEUED', 'RUNNING') THEN 'PENDING'::stage_status
            ELSE 'SKIPPED'::stage_status END,
       CASE WHEN status IN ('QUEUED', 'RUNNING') THEN NULL ELSE COALESCE(finished_at, now()) END,
       CASE WHEN status IN ('QUEUED', 'RUNNING') THEN NULL
            ELSE 'Risk calculation was added after this analysis was run.' END
FROM analyses
ON CONFLICT (analysis_id, stage, attempt_number) DO NOTHING;
