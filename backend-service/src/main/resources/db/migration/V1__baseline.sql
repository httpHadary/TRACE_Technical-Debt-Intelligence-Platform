-- ---------------------------------------------------------------------
-- ENUM TYPES
-- ---------------------------------------------------------------------
CREATE TYPE enum_analysis_stages AS ENUM (
    'REPO_MINING',
    'DATA_GATHERING',
    'DATA_PREPROCESSING',
    'SATD_DETECTION',
    'DEPENDENCY_GRAPH_GENERATION',
    'ARCHITECTURE_ANALYSIS',
    'TD_PREDICTION',
    'FINAL_ASSESSMENT'
);

CREATE TYPE analysis_status AS ENUM (
    'QUEUED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'
);

CREATE TYPE stage_status AS ENUM (
    'PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'SKIPPED'
);

CREATE TYPE repo_permission AS ENUM ('read_only', 'read_write');

CREATE TYPE repo_owner_type AS ENUM ('User', 'Organization');


-- ---------------------------------------------------------------------
-- USERS & AUTH
-- ---------------------------------------------------------------------

-- users: GitHub accounts that sign in
CREATE TABLE users (
    user_id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,  -- internal user id
    github_id           BIGINT       NOT NULL UNIQUE,                     -- stable GitHub account id
    github_username     TEXT         NOT NULL,                            -- can change
    github_full_name    TEXT,
    github_profile_url  TEXT,
    email               TEXT,                                             -- may be null
    avatar_url          TEXT,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),              -- first sign-in
    last_login_at       TIMESTAMPTZ                                       -- most recent sign-in
);

-- github_credentials: OAuth tokens (encrypted), 1:1 with users
CREATE TABLE github_credentials (
    user_id             BIGINT PRIMARY KEY REFERENCES users (user_id) ON DELETE CASCADE,
    access_token_enc    BYTEA        NOT NULL,                            -- encrypted token for GitHub API calls
    refresh_token_enc   BYTEA,                                            -- may be null
    expires_at          TIMESTAMPTZ,
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT now()
);


-- ---------------------------------------------------------------------
-- REPOSITORIES
-- ---------------------------------------------------------------------

-- repositories: each GitHub repo, stored once
-- The owner is stored as plain GitHub data (owner_github_id + owner_github_username), not an FK, so repos owned by organizations or people who never signed in can be stored.
CREATE TABLE repositories (
    repository_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    github_repository_id      BIGINT           NOT NULL UNIQUE,
    owner_github_id     BIGINT           NOT NULL,                        -- stable GitHub id of the owner (user or org); NOT unique, one owner has many repos
    owner_github_username TEXT           NOT NULL,                        -- user or org that owns the repo (can change)
    owner_type          repo_owner_type  NOT NULL,
    repo_name           TEXT             NOT NULL,
    full_name           TEXT             NOT NULL UNIQUE,                 -- owner/repo_name
    description         TEXT,
    repo_url            TEXT             NOT NULL,
    clone_url           TEXT             NOT NULL,                        -- cloned by the Data service
    default_branch      TEXT,
    primary_language    TEXT,
    is_private          BOOLEAN          NOT NULL DEFAULT FALSE,
    synced_at           TIMESTAMPTZ                                       -- last metadata refresh
);
CREATE INDEX idx_repositories_owner ON repositories (owner_github_id);

-- repository_languages: languages used in a repo
CREATE TABLE repository_languages (
    repository_id       BIGINT NOT NULL REFERENCES repositories (repository_id) ON DELETE CASCADE,
    language            TEXT   NOT NULL,
    PRIMARY KEY (repository_id, language)
);

-- user_repositories: which repos a user can access
CREATE TABLE user_repositories (
    user_id             BIGINT NOT NULL REFERENCES users (user_id) ON DELETE CASCADE,
    repository_id       BIGINT NOT NULL REFERENCES repositories (repository_id) ON DELETE CASCADE,
    permission          repo_permission NOT NULL DEFAULT 'read_only',
    last_analyzed_at    TIMESTAMPTZ,
    PRIMARY KEY (user_id, repository_id)
);
CREATE INDEX idx_user_repositories_repo ON user_repositories (repository_id);


-- ---------------------------------------------------------------------
-- ANALYSES
-- ---------------------------------------------------------------------

-- analyses: one row per analysis run
CREATE TABLE analyses (
    analysis_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repository_id       BIGINT          NOT NULL REFERENCES repositories (repository_id) ON DELETE CASCADE,
    requested_by        BIGINT          NOT NULL REFERENCES users (user_id),
    branch              TEXT            NOT NULL,
    commit_sha          TEXT            NOT NULL,                         -- exact commit analysed
    commit_date         TIMESTAMPTZ,                                      -- orders the trend graph
    status              analysis_status NOT NULL DEFAULT 'QUEUED',
    current_stage       enum_analysis_stages,                             -- stage shown on the progress bar
    error_message       TEXT,
    idempotency_key     TEXT,                                             -- stops duplicate requests (per user)
    data_job_id         TEXT,                                             -- job id inside the Data service
    ai_model_version    TEXT,
    analyzer_meta       JSONB,                                            -- SonarQube version, profile, rules hash
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT now(),
    started_at          TIMESTAMPTZ,
    finished_at         TIMESTAMPTZ CHECK(finished_at >= started_at),
    CONSTRAINT uq_analyses_idempotency UNIQUE (requested_by, idempotency_key),
    CONSTRAINT uq_analyses_id_repo UNIQUE (analysis_id, repository_id)
);
CREATE INDEX idx_analyses_repo_commit_date ON analyses (repository_id, commit_date);
CREATE INDEX idx_analyses_status           ON analyses (status);

-- analysis_stages: progress of each pipeline stage
CREATE TABLE analysis_stages (
    stage_execution_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    analysis_id         BIGINT               NOT NULL REFERENCES analyses (analysis_id) ON DELETE CASCADE,
    stage               enum_analysis_stages NOT NULL,
    attempt_number      INTEGER              NOT NULL DEFAULT 1 CHECK (attempt_number >= 1),
    status              stage_status         NOT NULL DEFAULT 'PENDING',
    started_at          TIMESTAMPTZ,
    finished_at         TIMESTAMPTZ CHECK(finished_at >= started_at),
    error_message       TEXT,
    CONSTRAINT uq_analysis_stage_attempt UNIQUE (analysis_id, stage, attempt_number)
);

-- analysis_summaries: cached dashboard totals (1:1 with analyses)
CREATE TABLE analysis_summaries (
    analysis_id                 BIGINT PRIMARY KEY REFERENCES analyses (analysis_id) ON DELETE CASCADE,
    total_files_analyzed        INTEGER,
    high_risk_files             INTEGER,                                  -- HIGH + CRITICAL
    total_td_minutes            BIGINT,                                   -- sum of Sonar TD
    total_adjusted_remediation  NUMERIC,                                  -- architecture-adjusted effort
    total_satd                  INTEGER,
    dependency_edges            INTEGER,
    avg_dependencies_per_file   NUMERIC,
    files_in_cycles             INTEGER,
    largest_scc_size            INTEGER,
    project_ncloc               BIGINT,
    project_debt_ratio          NUMERIC,
    calculated_at               TIMESTAMPTZ
);


-- ---------------------------------------------------------------------
-- FILES (HUB)
-- ---------------------------------------------------------------------

-- analysis_files: one row per file per analysis (hub)
CREATE TABLE analysis_files (
    file_id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY ,
    analysis_id         BIGINT  NOT NULL,
    repository_id       BIGINT  NOT NULL,
    path                TEXT    NOT NULL,                                 -- full path from repo root
    file_name           TEXT    NOT NULL,
    file_extension      TEXT,                                             -- java, ts, py
    language            TEXT,                                             -- java / js / ts / python / c / cpp
    is_package_info    BOOLEAN NOT NULL DEFAULT FALSE,                    -- package-info.java (no metrics apply)
    lineage_id          BIGINT,                                           -- same file across renames (git -M)
    lineage_status      TEXT CHECK (lineage_status IN ('NEW','UNCHANGED','MODIFIED','RENAMED','DELETED')),
    file_age_days       INTEGER CHECK (file_age_days >= 0),
    CONSTRAINT uq_analysis_files_path        UNIQUE (analysis_id, path),
    CONSTRAINT uq_analysis_files_file_in_run UNIQUE (file_id, analysis_id),
    CONSTRAINT fk_files_analysis_repo FOREIGN KEY (analysis_id, repository_id) REFERENCES analyses (analysis_id, repository_id) ON DELETE CASCADE
);
CREATE INDEX idx_analysis_files_repo    ON analysis_files (repository_id);
CREATE INDEX idx_analysis_files_lineage ON analysis_files (lineage_id);

-- detailed_file_insights: AI risk and remediation effort
CREATE TABLE detailed_file_insights (
    analysis_file_id            BIGINT NOT NULL,
    analysis_id                 BIGINT NOT NULL,
    risk_score                  NUMERIC(5,4) CHECK (risk_score BETWEEN 0 AND 1),
    risk_level                  TEXT CHECK (risk_level IN ('LOW','MEDIUM','HIGH','CRITICAL')),
    base_remediation_minutes    NUMERIC,                                  -- model effort before architecture
    adjusted_remediation_minutes NUMERIC,                                 -- final effort shown as 'debt'
    scc_id                      BIGINT,                                   -- dependency-cycle group id
    scc_size                    INTEGER,
    priority_score              NUMERIC,
    priority_rank               INTEGER,                                  -- 1 = fix first (per analysis)
    model_version               TEXT,
    PRIMARY KEY (analysis_file_id, analysis_id),
    CONSTRAINT fk_insights_file FOREIGN KEY (analysis_file_id, analysis_id) REFERENCES analysis_files (file_id, analysis_id) ON DELETE CASCADE,
    CONSTRAINT uq_insights_priority_rank UNIQUE (analysis_id, priority_rank) DEFERRABLE INITIALLY DEFERRED
);

-- satd_comments: self-admitted technical debt comments
CREATE TABLE satd_comments (
    comment_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    analysis_id         BIGINT NOT NULL,
    analysis_file_id    BIGINT NOT NULL,
    line_start          INTEGER,
    line_end            INTEGER,
    comment_text        TEXT   NOT NULL,
    satd_type           TEXT CHECK (satd_type IN('DESIGN', 'REQUIREMENT', 'DEFECT', 'TEST', 'DOCUMENTATION')),
    confidence          NUMERIC(5,4) CHECK (confidence BETWEEN 0 AND 1),  -- CodeBERT probability
    model_version       TEXT,
    CONSTRAINT fk_satd_file FOREIGN KEY (analysis_file_id, analysis_id) REFERENCES analysis_files (file_id, analysis_id) ON DELETE CASCADE,
    CONSTRAINT chk_satd_lines CHECK (line_end IS NULL OR line_start IS NULL OR line_end >= line_start)
);
CREATE INDEX idx_satd_analysis_file ON satd_comments (analysis_id, analysis_file_id);

-- file_dependencies: file -> file edges (CodeCharta)
CREATE TABLE file_dependencies (
    dependency_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    analysis_id         BIGINT NOT NULL,
    from_file_id        BIGINT NOT NULL,                                  -- file that depends on another
    to_file_id          BIGINT NOT NULL CHECK (to_file_id <> from_file_id),                                  -- file being depended on
    dependency_count    INTEGER NOT NULL DEFAULT 1 CHECK (dependency_count > 0),                       -- r_ij fallback: declaration-level reference count
    dependency_types TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[]
    CHECK (
        dependency_types <@ ARRAY[
            'usage',
            'inheritance',
            'implementation',
            'unknown'
        ]::TEXT[]
    ),
    source_declarations TEXT[],
    target_declarations TEXT[],
    source_kinds       TEXT[],
    target_kinds       TEXT[],
    is_cyclic_cc       BOOLEAN,
    is_pointing_upwards BOOLEAN,
    weight              NUMERIC CHECK (weight BETWEEN 0 AND 1),                                          -- edge weight w(i,j)
    CONSTRAINT uq_dependency_edge UNIQUE (analysis_id, from_file_id, to_file_id),
    CONSTRAINT fk_dep_from FOREIGN KEY (from_file_id, analysis_id) REFERENCES analysis_files (file_id, analysis_id) ON DELETE CASCADE,
    CONSTRAINT fk_dep_to FOREIGN KEY (to_file_id, analysis_id) REFERENCES analysis_files (file_id, analysis_id) ON DELETE CASCADE
);
CREATE INDEX idx_dependencies_to ON file_dependencies (analysis_id, to_file_id);

-- file_architecture_metrics: CodeCharta per-file dependency counts
CREATE TABLE file_architecture_metrics (
    analysis_file_id        BIGINT PRIMARY KEY REFERENCES analysis_files (file_id) ON DELETE CASCADE,
    outgoing_dependencies   INTEGER NOT NULL DEFAULT 0 CHECK (outgoing_dependencies >= 0),
    incoming_dependencies   INTEGER NOT NULL DEFAULT 0 CHECK (incoming_dependencies >= 0)
);

-- file_cochange: to calculate how many commits changed both file A and B
CREATE TABLE file_cochange (
    analysis_id      BIGINT  NOT NULL,
    file_a_id        BIGINT  NOT NULL,
    file_b_id        BIGINT  NOT NULL,
    cochange_count   INTEGER NOT NULL CHECK (cochange_count > 0),
    PRIMARY KEY (analysis_id, file_a_id, file_b_id),
    CONSTRAINT chk_cochange_order CHECK (file_a_id < file_b_id),
    CONSTRAINT fk_cochange_a FOREIGN KEY (file_a_id, analysis_id) REFERENCES analysis_files (file_id, analysis_id) ON DELETE CASCADE,
    CONSTRAINT fk_cochange_b FOREIGN KEY (file_b_id, analysis_id) REFERENCES analysis_files (file_id, analysis_id) ON DELETE CASCADE
);
CREATE INDEX idx_cochange_b ON file_cochange (analysis_id, file_b_id);

-- n_i: commits touching each file, counted by the same run as file_cochange
CREATE TABLE file_commit_counts (
    analysis_file_id  BIGINT PRIMARY KEY REFERENCES analysis_files (file_id) ON DELETE CASCADE,
    commits_in_window INTEGER NOT NULL CHECK (commits_in_window >= 0),
    window_days       INTEGER CHECK (window_days > 0)   -- NULL = all history
);


-- ---------------------------------------------------------------------
-- PER-FILE METRICS (all 1:1 with analysis_files)
-- ---------------------------------------------------------------------

-- td_forecasts: Chronos TD forecasts
CREATE TABLE td_forecasts (
    forecast_id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    analysis_id             BIGINT NOT NULL,
    analysis_file_id        BIGINT NOT NULL,
    predicted_td_minutes    NUMERIC CHECK(predicted_td_minutes >= 0),
    predicted_file_risk     NUMERIC,
    commits_last_90_days    INTEGER,
    ai_model_version        TEXT   NOT NULL,
    generated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_forecast UNIQUE (analysis_id, analysis_file_id, ai_model_version),
    CONSTRAINT fk_forecast_file FOREIGN KEY (analysis_file_id, analysis_id) REFERENCES analysis_files (file_id, analysis_id) ON DELETE CASCADE
);
CREATE INDEX idx_forecasts_file ON td_forecasts (analysis_file_id);

-- file_sonar_metrics: SonarQube measures (Data service)
CREATE TABLE file_sonar_metrics (
    analysis_file_id                BIGINT PRIMARY KEY REFERENCES analysis_files (file_id) ON DELETE CASCADE,
    bugs                            INTEGER NOT NULL DEFAULT 0,
    vulnerabilities                 INTEGER NOT NULL DEFAULT 0,
    code_smells                     INTEGER NOT NULL DEFAULT 0,
    violations                      INTEGER NOT NULL DEFAULT 0,           -- bugs + vulnerabilities + smells
    blocker_violations              INTEGER NOT NULL DEFAULT 0,
    critical_violations             INTEGER NOT NULL DEFAULT 0,
    major_violations                INTEGER NOT NULL DEFAULT 0,
    minor_violations                INTEGER NOT NULL DEFAULT 0,
    info_violations                 INTEGER NOT NULL DEFAULT 0,
    sqale_index                     BIGINT  NOT NULL DEFAULT 0,           -- maintainability debt (minutes)
    reliability_remediation_effort  BIGINT  NOT NULL DEFAULT 0,           -- minutes to fix bugs
    security_remediation_effort     BIGINT  NOT NULL DEFAULT 0,           -- minutes to fix vulnerabilities
    total_principal                 BIGINT GENERATED ALWAYS AS (sqale_index + reliability_remediation_effort + security_remediation_effort) STORED,
    td_density                      NUMERIC GENERATED ALWAYS AS ((sqale_index + reliability_remediation_effort + security_remediation_effort)::NUMERIC / NULLIF(ncloc, 0)) STORED,                                   -- TD minutes per code line
    sqale_debt_ratio                NUMERIC(10,4),                        -- TD / (30 min x ncloc), in %
    sqale_rating                    SMALLINT CHECK (sqale_rating      BETWEEN 1 AND 5),  -- A-E
    reliability_rating              SMALLINT CHECK (reliability_rating BETWEEN 1 AND 5),
    security_rating                 SMALLINT CHECK (security_rating    BETWEEN 1 AND 5),
    ncloc                           INTEGER NOT NULL DEFAULT 0,           -- no blanks or comments
    lines                           INTEGER NOT NULL DEFAULT 0,
    comment_lines                   INTEGER NOT NULL DEFAULT 0,
    comment_lines_density           NUMERIC(6,2),                         -- %
    complexity                      INTEGER,                              -- cyclomatic
    cognitive_complexity            INTEGER,
    duplicated_blocks               INTEGER NOT NULL DEFAULT 0,
    duplicated_lines                INTEGER NOT NULL DEFAULT 0,
    duplicated_lines_density        NUMERIC(6,2),                         -- %
    classes                         INTEGER,
    functions                       INTEGER,
    statements                      INTEGER
);

-- file_ck_metrics: CK object-oriented metrics (CKJM); NULLs = n/a
CREATE TABLE file_ck_metrics (
    analysis_file_id    BIGINT PRIMARY KEY REFERENCES analysis_files (file_id) ON DELETE CASCADE,
    has_ck              BOOLEAN NOT NULL DEFAULT FALSE,                   -- false if no compiled class
    n_classes           INTEGER,
    wmc                 DOUBLE PRECISION,                                 -- weighted methods per class
    dit                 DOUBLE PRECISION,                                 -- depth of inheritance tree
    noc                 DOUBLE PRECISION,                                 -- direct subclasses
    cbo                 DOUBLE PRECISION,                                 -- coupling between objects
    rfc                 DOUBLE PRECISION,                                 -- response for a class
    lcom                DOUBLE PRECISION,                                 -- Chidamber-Kemerer
    lcom3               DOUBLE PRECISION,                                 -- Henderson-Sellers
    ca                  DOUBLE PRECISION,                                 -- afferent coupling
    ce                  DOUBLE PRECISION,                                 -- efferent coupling
    npm                 DOUBLE PRECISION,                                 -- public methods
    loc                 DOUBLE PRECISION,                                 -- bytecode size
    dam                 DOUBLE PRECISION,                                 -- share of private/protected fields
    moa                 DOUBLE PRECISION,                                 -- fields typed as project classes
    mfa                 DOUBLE PRECISION,                                 -- inherited / usable methods
    cam                 DOUBLE PRECISION,                                 -- cohesion via parameter types
    ic                  DOUBLE PRECISION,                                 -- inheritance coupling
    cbm                 DOUBLE PRECISION,                                 -- coupling between methods
    amc                 DOUBLE PRECISION,                                 -- average method size (bytecode)
    max_cc              DOUBLE PRECISION,                                 -- highest method complexity
    avg_cc              DOUBLE PRECISION                                  -- average method complexity
);

-- file_halstead_metrics: Halstead + method complexity (javalang)
CREATE TABLE file_halstead_metrics (
    analysis_file_id    BIGINT PRIMARY KEY REFERENCES analysis_files (file_id) ON DELETE CASCADE,
    has_halstead        BOOLEAN NOT NULL DEFAULT FALSE,                   -- false if not Java / not parsed
    parse_ok            BOOLEAN NOT NULL DEFAULT FALSE,
    n1                  INTEGER,                                          -- distinct operators
    n2                  INTEGER,                                          -- distinct operands
    big_n1              INTEGER,                                          -- total operators
    big_n2              INTEGER,                                          -- total operands
    vocabulary          INTEGER,                                          -- n1 + n2
    length              INTEGER,                                          -- N1 + N2
    volume              DOUBLE PRECISION,                                 -- length x log2(vocabulary)
    difficulty          DOUBLE PRECISION,                                 -- (n1 / 2) x (N2 / n2)
    effort              DOUBLE PRECISION,                                 -- difficulty x volume
    fn_count            INTEGER,                                          -- methods + constructors parsed
    fn_complexity_max   INTEGER,
    fn_complexity_mean  DOUBLE PRECISION,
    fn_cx_dist_1        INTEGER,                                          -- complexity [1,2)
    fn_cx_dist_2        INTEGER,                                          -- [2,4)
    fn_cx_dist_4        INTEGER,                                          -- [4,6)
    fn_cx_dist_6        INTEGER,                                          -- [6,8)
    fn_cx_dist_8        INTEGER,                                          -- [8,10)
    fn_cx_dist_10       INTEGER,                                          -- [10,12)
    fn_cx_dist_12       INTEGER                                           -- 12+
);

-- file_git_metrics: Git activity (Data service)
CREATE TABLE file_git_metrics (
    analysis_file_id            BIGINT PRIMARY KEY REFERENCES analysis_files (file_id) ON DELETE CASCADE,
    commit_count                INTEGER,                                  -- since previous snapshot
    lines_added                 BIGINT,
    lines_deleted               BIGINT,
    code_churn                  BIGINT,                                   -- added + deleted
    contributors_count          INTEGER,
    window_days                 INTEGER,                                  -- days since previous snapshot
    commits_21d                 INTEGER,
    commits_30d                 INTEGER,
    commits_90d                 INTEGER,                                  -- dashboard
    commits_180d                INTEGER,
    lines_churned_21d           BIGINT,
    lines_churned_30d           BIGINT,
    lines_churned_90d           BIGINT,
    lines_churned_180d          BIGINT,
    churn_slope_21d             DOUBLE PRECISION,                         -- lines/week
    churn_slope_30d             DOUBLE PRECISION,
    churn_slope_90d             DOUBLE PRECISION,
    churn_slope_180d            DOUBLE PRECISION,
    commit_acceleration         DOUBLE PRECISION,                         -- last 7 days minus previous 7
    churn_acceleration          DOUBLE PRECISION,
    commit_burstiness_180d      DOUBLE PRECISION,                         -- variance/mean (1 = random)
    churn_burstiness_180d       DOUBLE PRECISION,
    knowledge_fragmentation_180d DOUBLE PRECISION,                        -- author entropy (0 = single author)
    major_author_commits        INTEGER                                   -- top author, all history
);


-- ---------------------------------------------------------------------
-- VIEW: Get the cochange between 2 files
-- ---------------------------------------------------------------------
CREATE VIEW vw_dependency_weight_inputs AS
SELECT
    d.analysis_id,
    d.dependency_id,
    d.from_file_id,                                   -- i
    d.to_file_id,                                     -- j
    d.dependency_types,
    d.dependency_count                                      AS reference_count,   -- r_ij (fallback)
    nf.commits_in_window AS n_i,
    CASE
        WHEN nf.analysis_file_id IS NULL THEN NULL
        ELSE LEAST(
                COALESCE(c.cochange_count, 0),
                nf.commits_in_window
             )
        END AS n_ij,              -- enforces n_ij <= n_i
    SUM(d.dependency_count) OVER (PARTITION BY d.analysis_id, d.to_file_id) AS total_refs_into_target,
    d.dependency_count::NUMERIC
      / SUM(d.dependency_count) OVER (PARTITION BY d.analysis_id, d.to_file_id) AS reference_share
FROM file_dependencies d
         LEFT JOIN file_cochange c
                   ON c.analysis_id = d.analysis_id
                       AND c.file_a_id   = LEAST(d.from_file_id, d.to_file_id)
                       AND c.file_b_id   = GREATEST(d.from_file_id, d.to_file_id)
         LEFT JOIN file_commit_counts nf ON nf.analysis_file_id = d.from_file_id;


-- ---------------------------------------------------------------------
-- VIEW: TD mart, all per-file metric columns combined
-- ---------------------------------------------------------------------
CREATE VIEW vw_td_mart_findings AS
SELECT
    f.analysis_id,
    f.file_id AS analysis_file_id,
    -- SonarQube
    s.bugs, s.vulnerabilities, s.code_smells, s.violations,
    s.blocker_violations, s.critical_violations, s.major_violations,
    s.minor_violations, s.info_violations,
    s.sqale_index, s.reliability_remediation_effort, s.security_remediation_effort,
    s.total_principal, s.td_density, s.sqale_debt_ratio,
    s.sqale_rating, s.reliability_rating, s.security_rating,
    s.ncloc, s.lines, s.comment_lines, s.comment_lines_density,
    s.complexity, s.cognitive_complexity,
    s.duplicated_blocks, s.duplicated_lines, s.duplicated_lines_density,
    s.classes, s.functions, s.statements,
    -- CK
    c.has_ck, c.n_classes, c.wmc, c.dit, c.noc, c.cbo, c.rfc, c.lcom, c.lcom3,
    c.ca, c.ce, c.npm, c.loc, c.dam, c.moa, c.mfa, c.cam, c.ic, c.cbm, c.amc,
    c.max_cc, c.avg_cc,
    -- Halstead
    h.has_halstead, h.parse_ok, h.n1, h.n2, h.big_n1, h.big_n2,
    h.vocabulary, h.length, h.volume, h.difficulty, h.effort,
    h.fn_count, h.fn_complexity_max, h.fn_complexity_mean,
    h.fn_cx_dist_1, h.fn_cx_dist_2, h.fn_cx_dist_4, h.fn_cx_dist_6,
    h.fn_cx_dist_8, h.fn_cx_dist_10, h.fn_cx_dist_12,
    -- Git
    g.commit_count, g.lines_added, g.lines_deleted, g.code_churn,
    g.contributors_count, g.window_days,
    g.commits_21d, g.commits_30d, g.commits_90d, g.commits_180d,
    g.lines_churned_21d, g.lines_churned_30d, g.lines_churned_90d, g.lines_churned_180d,
    g.churn_slope_21d, g.churn_slope_30d, g.churn_slope_90d, g.churn_slope_180d,
    g.commit_acceleration, g.churn_acceleration,
    g.commit_burstiness_180d, g.churn_burstiness_180d,
    g.knowledge_fragmentation_180d, g.major_author_commits
FROM analysis_files f
         LEFT JOIN file_sonar_metrics     s ON s.analysis_file_id = f.file_id
         LEFT JOIN file_ck_metrics        c ON c.analysis_file_id = f.file_id
         LEFT JOIN file_halstead_metrics  h ON h.analysis_file_id = f.file_id
         LEFT JOIN file_git_metrics       g ON g.analysis_file_id = f.file_id;