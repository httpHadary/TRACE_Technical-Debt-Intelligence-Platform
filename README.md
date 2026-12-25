
# TRACE
### Technical Debt Intelligence

## Run the backend and AI service

Copy `.env.example` to `.env`, set the GitHub OAuth credentials and a
Base64-encoded 32-byte `TRACE_TOKEN_ENCRYPTION_KEY`, then start the services:

```bash
docker compose up --build
```

The backend is available at `http://localhost:8080`. Compose connects it to the
AI service at `http://ai-service:8000` on the private Docker network. The AI
service accepts analysis triggers at `/internal/analyses` and delegates TD mart
and CodeCharta runs to the data service. Set `SONAR_URL` and `SONAR_TOKEN` in
`.env`; Compose now starts SonarQube with a dedicated PostgreSQL database, and
the data service reaches it at `http://sonarqube:9000`. On first start, open
`http://localhost:9000`, sign in with `admin` / `admin`, change the password,
and create a user token for analysis. Put that token in `SONAR_TOKEN`, then
recreate the pipeline services with `docker compose up -d data-service ai-service backend-service`.
Pipeline
artifacts are stored in the `data_pipeline_results` Docker volume. This first
data-service integration clones public GitHub URLs; private-repository access
needs the backend-brokered GitHub App token flow before production use. Set
`TD_PIPELINE_WEEKS=2` for a small smoke run; the default 150-week history can
take a long time and requires substantially more resources.

SonarQube uses a separate PostgreSQL container, credential, network, and data
volume from TRACE. Its Elasticsearch indexes, extensions, and logs use
additional persistent volumes. On Linux, SonarQube requires the host setting
`vm.max_map_count` to be at least `524288` before startup. Production should
use a separately managed database host for SonarQube as well.

Compose waits for PostgreSQL and AI readiness before starting the backend. A
one-shot `database-init` service creates or updates the least-privilege
application role, including on an existing Postgres volume. Re-run it after
changing database credentials with `docker compose run --rm database-init`.
The database volume is persistent, but backups and restore procedures must be
configured separately before public production use.

The Compose file is a local/single-host starting point, not a complete public
production deployment. Production still needs an external secrets provider,
off-host backups with tested restores, HTTPS through a reverse proxy, and
measured resource limits. PostgreSQL remains bound to localhost for optional
host administration; remove its `ports` mapping when host access is not needed.

**Every problem leaves a trace.**

Detect. Predict. Prioritize. Remediate.

## Project Description

TRACE is an AI-powered Technical Debt Intelligence Platform designed to help software engineering teams understand, manage, and reduce technical debt throughout the software development lifecycle.

Unlike conventional static analysis tools that provide isolated snapshots of code quality, TRACE combines repository mining, static analysis, machine learning, natural language processing, and large language models to deliver a comprehensive view of a software system's technical health.

The platform goes beyond identifying existing code quality issues by analyzing software evolution, predicting future debt accumulation, assessing architectural risks, and providing actionable, data-driven remediation recommendations.

TRACE aims to transform technical debt management from a reactive maintenance activity into a proactive, measurable, and intelligent engineering process.

## Integrated MVP

TRACE contains two related but distinct AI workstreams:

- **Integrated analysis workflow:** the Spring Boot backend triggers the Python AI service, which orchestrates repository analysis stages and coordinates the data-service pipeline. Analysis progress and collected evidence are persisted for retrieval through the backend APIs.
- **Offline forecasting MVP and research:** the standalone AI MVP connects explicit analysis columns, independent SATD evidence and persistence forecasts without requiring a production scan or model download. It remains a separate evidence and experimentation path; it should not be confused with a fully integrated predictive-model pipeline.

For the integrated AI service, start with the [AI service index](documentations/ai-service/README.md) and [executable quick start](documentations/ai-service/MVP.md). Application code is under `ai-service/app/`, tests under `ai-service/tests/`, and detailed guides under `documentations/ai-service/`.

See the [consolidation map](documentations/ai-service/MIGRATION.md) for current entry points and source PR provenance, and the [original migration guide](documentations/TECHDEBT360_MVP_MIGRATION.md) for its historical source revision. Older phase notes below retain historical paths; use the current index for runnable commands.

## Project Scope

TRACE covers the technical debt lifecycle through the following capabilities:

- **Technical Debt Detection:** Identify and classify code, design, architecture, and test debt using static analysis and custom detection techniques.
- **Self-Admitted Technical Debt Detection:** Extract and classify technical debt explicitly acknowledged in source code comments using NLP techniques.
- **Repository Mining:** Analyze Git history, commits, pull requests, contributors, and code evolution to understand development patterns and their relationship with technical debt.
- **Technical Debt Prediction:** Apply machine learning to forecast future debt accumulation, maintainability degradation, and file-level risk.
- **Architecture Analysis:** Detect architectural and design smells, dependency issues, and structural weaknesses across software modules.
- **Debt Prioritization:** Rank identified debt items based on severity, change frequency, defect probability, business criticality, remediation effort, and architectural impact.
- **AI-Assisted Remediation:** Generate refactoring recommendations and code improvements using large language models.
- **Remediation Impact Tracking:** Measure changes in code quality, maintainability, and technical debt before and after remediation.
- **Return on Investment Estimation:** Estimate the expected benefits and effort associated with resolving individual debt items.
- **Explainable AI:** Provide transparent explanations of machine learning predictions and prioritization decisions.
- **Analytics and Visualization:** Present technical debt insights, risk assessments, architectural dependencies, and remediation progress through interactive dashboards.

## Frontend development

The canonical React/Vite application is in `frontend-service/`. Compose builds this directory and proxies browser API, OAuth, callback, and logout paths to the backend. Keep server credentials in the ignored root `.env`; only non-sensitive configuration may use `VITE_` variables. For local GitHub OAuth, register `http://localhost:8080/login/oauth2/code/github` as the GitHub OAuth App callback URL and keep `FRONTEND_URL=http://localhost:5173`. See [frontend API integration](frontend-service/INTEGRATION.md) for the session, CSRF, endpoint, and deployment contract.

From the repository root, start the backend and its required dependencies first:

```powershell
docker compose up -d backend-service
docker compose ps
```

Then install and start the frontend from a second PowerShell window:

```powershell
cd frontend-service
corepack pnpm install --frozen-lockfile
corepack pnpm dev --host localhost
```

Open `http://localhost:5173/` so the browser host matches the OAuth session origin.

Use Node.js 22 and the pnpm version declared in `frontend-service/package.json`. Run `corepack pnpm typecheck` and `corepack pnpm build` from `frontend-service/`. Run `docker compose build` and `docker compose up` from the repository root for the Compose stack.

## TechDebt360 MVP: current implementation

The persistence-only flow is implemented. See [run instructions](ai-service/ai-core/prediction/forecasting_mvp/PERSISTENCE.md) and the [implementation/verification report](ai-service/ai-core/docs/PERSISTENCE_IMPLEMENTATION_REPORT.md).

Use `persistence-build`, `persistence-import`, `persistence-verify` and `persistence-serve` for the active MVP; older multi-model commands below retain their research-only scope.

For the current MVP direction, use the [persistence-only workflow](ai-service/ai-core/architecture-redesign/2026-10-13-forecasting-mvp/MVP_FORECASTING_PLAN.md) and [repository index](ai-service/ai-core/docs/MVP_REPOSITORY_INDEX.md), updated 2026-10-30.

Chronos-2 and hybrid studies remain archived research; they are not active forecast stages. The phase entries below retain their historical execution boundaries.

Start with [MODULE_LEVEL_README.md](ai-service/ai-core/docs/MODULE_LEVEL_README.md) for the corrected missing-value, evidence, calendar, output and compatibility contracts.

- [REPAIR_REPORT.md](ai-service/ai-core/docs/REPAIR_REPORT.md): repair coverage and validation limits.
- [CHANGES.md](ai-service/ai-core/docs/CHANGES.md): current repair and historical changelog.
- [TESTED_ENVIRONMENT.txt](ai-service/ai-core/TESTED_ENVIRONMENT.txt): tested dependencies.
- `ai-service/ai-core/tests/`: offline regression and end-to-end checks.
- [FORECASTING.md](ai-service/ai-core/docs/FORECASTING.md): additive 90/91-day forecasting datasets, historical graphs, and reproducible M0–M2 evaluation commands.
- [M3_M4_DESIGN.md](ai-service/ai-core/docs/M3_M4_DESIGN.md): causal TCN and GraphSAGE–TCN data interfaces.
- [MILESTONE1_REPORT.md](ai-service/ai-core/docs/MILESTONE1_REPORT.md): implementation evidence and remaining gates.

```bash
cd ai-service/ai-core
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

Missing values remain missing. Offline software PASS is not scientific approval or permission to rescan, train, or execute the separate TechDebt360 V3 experiment.

## MVP phase status

Phase 0 verification, Phase 1 ingestion and Phase 2 exact-target construction are available in [`ai-service/ai-core/prediction/forecasting_mvp/`](ai-service/ai-core/prediction/forecasting_mvp/README.md). See [`PHASE_2_IMPLEMENTATION_REPORT.md`](ai-service/ai-core/docs/PHASE_2_IMPLEMENTATION_REPORT.md) for dataset statistics, limitations and test evidence.

[`GITHUB_SYNC.md`](ai-service/ai-core/docs/GITHUB_SYNC.md) documents the central repository and safe sync.

Phase 2.1 adds raw-SQL validation, independence diagnostics and a strict past-only input boundary. See [PHASE_2_1_VALIDATION_REPORT.md](ai-service/ai-core/docs/PHASE_2_1_VALIDATION_REPORT.md) and [small evidence files](ai-service/ai-core/examples/phase2_1/README.md). The Phase 2 dataset and splits remain frozen.

Phase 3 statistical baselines have been implemented and evaluated on those frozen cohorts. See [PHASE_3_IMPLEMENTATION_REPORT.md](ai-service/ai-core/docs/PHASE_3_IMPLEMENTATION_REPORT.md) and [results](ai-service/ai-core/examples/phase3/README.md). Persistence, rolling mean and linear trend are available through the offline `run-baselines` command. Full pretrained benchmarks, CatBoost and dashboards remain outside this implementation.

Phase 4.1 now admits a separate CPU Chronos-2 Small runtime and a six-context training/validation smoke test. See [PHASE_4_1_IMPLEMENTATION_REPORT.md](ai-service/ai-core/docs/PHASE_4_1_IMPLEMENTATION_REPORT.md) and [smoke evidence](ai-service/ai-core/examples/phase4_1/README.md). Phase 4.1 stopped at that boundary; its separately authorized evaluation follows below.

Phase 4.2 evaluates the pinned Chronos model against the original baselines on the unchanged validation, temporal-test and held-repository cohorts. See [PHASE_4_2_IMPLEMENTATION_REPORT.md](ai-service/ai-core/docs/PHASE_4_2_IMPLEMENTATION_REPORT.md) and [comparison evidence](ai-service/ai-core/examples/phase4_2/README.md) for coverage, failure handling, point/interval metrics and limitations. Later phases remain unauthorized.

Phase 4.2.1 hardens typed inference recovery and audits only the 12 previously failed contexts. The original experiment remains frozen. See the [diagnostic report](ai-service/ai-core/docs/PHASE_4_2_1_DIAGNOSTIC_REPORT.md) and [diagnostic evidence](ai-service/ai-core/examples/phase4_2_1/README.md). No benchmark was rerun.

Phase 5.1 adds an isolated [schema-v2 data foundation](ai-service/ai-core/prediction/forecasting_multilanguage/README.md): read-only source adapters, F0/F1 features, exact target-status construction and a strict past-only input boundary. [Implementation/data-readiness report](ai-service/ai-core/docs/PHASE_5_1_IMPLEMENTATION_REPORT.md). F2 and the real non-Java pilot remain blocked; no training, inference or scans were run. Earlier experiments stay frozen.

Phase 5.2 pins three real development sources and their historical code states. See the [preflight report](ai-service/ai-core/docs/PHASE_5_2_PREFLIGHT_REPORT.md), [candidate decision](ai-service/ai-core/docs/REAL_PILOT_REPOSITORY_CANDIDATES.md), [future collection plan](ai-service/ai-core/docs/HISTORICAL_SCAN_EXECUTION_PLAN.md) and [small metadata evidence](ai-service/ai-core/examples/phase5_2/README.md).

Collection remains blocked by explicit scope, live-domain, build/runtime and resource gates. The new `forecasting_multilanguage.preflight` command only inspects Git source metadata; it cannot run a build, scanner or model.

## Repository map

- `ai-service/ai-core/prediction/forecasting_mvp/` — active persistence MVP and serving flow.
- `ai-service/ai-core/prediction/forecasting_multilanguage/` — multi-language ingestion and readiness contracts.
- `ai-service/ai-core/prediction/forecasting/` and `ai-service/ai-core/prediction/forecasting_research/` — forecasting foundations and archived studies.
- `ai-service/ai-core/tests/` — regression, integration, and validation tests.
- `ai-service/ai-core/examples/` — reproducible evidence and phase artifacts.
- `ai-service/ai-core/architecture-redesign/` — architecture plans and design decisions.
- `ai-service/ai-core/research/` — research inputs and experiment records.
- `ai-service/ai-core/tools/` — build, recovery, inspection, and verification utilities.
- `.github/` — TRACE repository governance files retained from the destination branch.

## TRACE service status

The Java/Spring Boot backend provides authentication, GitHub integration, analysis lifecycle management, and REST APIs for the TRACE frontend. It communicates with the Python AI service, which orchestrates the analysis workflow and coordinates data collection through the data service.

### Backend and GitHub integration

- **GitHub OAuth2 authentication** with server-side session management.
- **Secure credential handling**, keeping GitHub access tokens on the backend.
- **Session security** with CSRF protection and configurable CORS for frontend integration.
- **GitHub data access**, including repositories, organizations, repository details, languages, branches, and commits.
- **Repository synchronization**, maintaining the local repository catalog and user access relationships.
- **API error handling** for authentication failures, permissions, rate limits, and upstream GitHub errors.

### Analysis workflow and orchestration

- **Analysis submission:** create an analysis for a selected repository, branch, and commit.
- **Workflow orchestration:** trigger the Python AI service and coordinate the multi-stage analysis workflow.
- **Stage tracking:** persist and expose analysis progress, stage status, and execution failures.
- **Final assessment:** assemble and persist the assessment produced from the collected analysis evidence.
- **Result retrieval:** expose analysis summaries, file-level results and metrics, individual file details, dependency graphs, SATD comments, and technical-debt trend/forecast data.
- **Request reliability:** support idempotent analysis creation and validation of analysis ownership.

### API and frontend integration

The frontend communicates with the backend through authenticated REST APIs and a server-managed session; it does not handle GitHub access tokens directly. Analysis endpoints are scoped to the authenticated user and support pagination, sorting, or filtering where applicable. Detailed endpoint contracts and frontend integration instructions are maintained in the [backend integration guide](documentations/TRACE_Frontend_API_Integration_Guide_v1.md).

### Current model-integration limitations

The analysis workflow currently collects and persists evidence and produces a final assessment. However, the risk and prediction models are not yet fully integrated with the persisted analysis evidence; some risk priorities and debt forecasts are heuristic or persistence-based fallbacks rather than model-derived predictions. These outputs should be interpreted according to their reported model status and limitations.

## Testing

Run the backend test suite from the backend service directory:

```bash
cd backend-service
./mvnw test
```

The Python MVP described above is retained as the offline evidence and persistence path; the two paths are intentionally kept separate while the service boundary is developed.

## Java analysis validation

The Java implementation and its validation suite cover source review, compiler-attributed dependencies, API migrations, debt comments, co-edit suggestions, and historical forecasts. See the [Java study and replay instructions](validation/ground_truth/java_study/README.md).
Run the AI service tests using the instructions in the [AI service quick start](documentations/ai-service/MVP.md).
