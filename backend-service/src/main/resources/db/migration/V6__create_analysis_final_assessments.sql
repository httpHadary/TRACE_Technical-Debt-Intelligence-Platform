
CREATE TABLE analysis_final_assessments (
                                            analysis_id BIGINT PRIMARY KEY
                                                REFERENCES analyses(analysis_id) ON DELETE CASCADE,

                                            schema_version TEXT NOT NULL,

                                            assessment_status TEXT NOT NULL
                                                CHECK (assessment_status IN ('COMPLETE', 'PARTIAL')),

                                            result JSONB NOT NULL,

                                            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                                            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_final_assessments_status
    ON analysis_final_assessments (assessment_status);
