# TRACE AI core

This directory contains the Python technical-debt analysis service migrated from
TechDebt360-MVP. It is kept separate from TRACE's Java and web services while the
service boundary is developed. All AI-service implementation and supporting files
live under `ai-service/ai-core/`; the prediction packages remain grouped under
`prediction/` within this directory.

## Components

- `prediction/forecasting_mvp/` — active persistence, API, and dashboard flow.
- `prediction/forecasting_multilanguage/` — language inventory, CFamily analysis, native evidence, and ingestion contracts.
- `prediction/forecasting/` — shared forecasting data and evaluation foundations.
- `prediction/forecasting_research/` — archived research-stage forecasting modules.
- `scripts` at this level — repository collection and pipeline entry points.
- `tools/` — recovery, inspection, build, and verification helpers.
- `examples/` — reproducible evidence and validation artifacts.
- `research/` — research records and experiment inputs.
- `architecture-redesign/` — architecture plans and implementation roadmaps.
- `docs/` — reports and phase documentation.
- `tests/` — offline regression and integration coverage.

## Running the service tests

Run from this directory so the `prediction.*` Python package paths resolve correctly:

```bash
cd ai-service/ai-core
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

CFamily native SonarQube execution remains explicitly blocked until an entitled
SonarQube server and CFamily license/plugin evidence are available. Build-free
Tree-sitter and optional Cppcheck analysis do not produce Sonar remediation
minutes.
