# Forecasting boundary

Persistence supplies the integrated forecast. The standalone
`forecast_observations` entry point accepts already-collected observations and
binds the latest origin to the requested repository and revision through
`persistence_flow.derive`. Its versioned contracts carry their own measurement
domain and scope. The integrated orchestration path loads the stored observations
from PostgreSQL.

## History in an integrated analysis

The TD Mart samples the requested commit's first-parent history on a weekly grid
and scans the exact requested commit in the final slot. PostgreSQL stores the
native project observations in `analysis_project_td_history`, scoped to the
analysis and deduplicated by commit SHA. The forecast bundle and backend debt
trend use this same series. Historical timestamps represent the sampled week,
and the exact origin uses its commit timestamp when available on the expected
UTC date. Repeated submissions remain separate analyses. The configured
`TD_PIPELINE_WEEKS` window and successful scans determine coverage.

Each series uses one identified SonarQube version and rules profile. Missing
components stay unknown. A missing exact-origin scan or unverified profile
produces an unavailable forecast. Separate runs and legacy file-derived totals
are kept out of the native project series. Previously completed analyses retain
their existing distinct-commit history. A fresh analysis collects the weekly
series for an earlier commit.

The integrated MVP requires `native_total_principal_minutes` as its forecast
target. Total principal is the sum of maintainability, reliability and security
remediation estimates in minutes. A forecast requires all three components from
the latest observation. An unknown component makes the latest stock and forecasts
null with `LATEST_OBSERVATION_MISSING_COMPONENT`. Changes across incompatible
domains or scopes are incomparable. SATD and architecture are tracked separately
from debt principal. Forecast availability does not establish accuracy. Current
accuracy remains `UNVALIDATED`.

Registered clocks remain separate: `revision_step: [3,4,12]` means measured
revisions with no calendar endpoint; `elapsed_day: [30,60,90]` means exact UTC
day endpoints. Do not relabel revision steps as days/weeks/months.

The [existing persistence guide](../../ai-service/app/prediction-models/prediction/forecasting_mvp/PERSISTENCE.md)
documents on-disk `build`, verification, evaluation and API bundles. Legacy CLI:

```bash
PYTHONPATH=ai-service/app/prediction-models python3 -m prediction.forecasting_mvp --help
```

Service callers use `app.prediction.forecasting_mvp.persistence_flow`; this is a
documented compatibility boundary over the existing implementation, not a second
forecast implementation.

## Opt-in research only

The [Milestone 1 module forecasting package](../../ai-service/app/prediction-models/docs/FORECASTING.md)
uses the change in module `sqale_index` for its research labels. The integrated
MVP obtains its forecasts through `forecasting_mvp.persistence_flow`.

The [Chronos handoff](chronos/DATA_ENGINEER_HANDOFF.md) describes the opt-in
Java-WebSocket shadow comparison. On an origin-pinned run, persistence and
Chronos use the same project rows, selected once from the TD Mart. Both use
the same debt stock in minutes and the same revision IDs. Chronos adds the
SonarQube, CK and Git covariates from those rows and uses up to the latest
90 distinct revisions. Both inputs are stored in PostgreSQL within one
collection transaction. Before inference, TRACE compares the Chronos revision
and target sequences with the corresponding tail of the persistence history.
A mismatch skips Chronos and the API continues to serve persistence.
