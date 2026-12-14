# Forecasting boundary

Persistence is the working default and only forecast method invoked by the MVP.
`forecast_observations` accepts an explicit already-collected observation source,
delegates to the existing `persistence_flow.derive`, and binds the latest origin
to request repository/revision. No scan, database, training or model weights are
needed. Existing v1 analyzer-component and v2/native accounting contracts remain
supported, with their own profile/domain/scope evidence.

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

The [Chronos guides](chronos/README.md) preserve historical handoff/results, not
production promotion. A separately approved local checkpoint/runtime is required
for real inference. No checkpoint was downloaded or inference run in this change.
The [benchmark router](benchmarks/ROUTING_POLICY.md) is available only by explicit
`app.benchmarks.router` import and injected research adapters. It is not called by
the MVP. Its narrow post-hoc repository/horizon rule is same-population research,
not a protected future holdout or a general accuracy claim.
