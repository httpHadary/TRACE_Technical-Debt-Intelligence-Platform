# TD Mart router execution report

**Status:** `ROUTER_EXECUTION_COMPLETE_TARGETS_AFTER_SEAL`

**Policy:** `java-websocket-h3-h4-chronos-quality-activity-v1`

**Route prediction seal:** `a5e36d806fa061b88833c84b205d2de1277e2c0d6fcc44732a6ad4126d5ead90`

## Execution

- Population: 226 origins / 678 endpoints.
- Chronos calls: 21 origin-level calls derived from selected origins and routing code, each producing the registered 3/4/12 path once. This count is not a separately instrumented adapter-call log; horizon 12 is always selected from persistence.
- Chronos-selected endpoints: 42 (Java-WebSocket at horizons 3 and 4).
- Persistence-selected endpoints: 636.
- Selected Chronos failures/fallbacks: 0.
- Target values were decoded only after the route prediction seal.
- Route scoring runtime after model initialization: 3.32 seconds.
- Peak RSS: 908,636,160 bytes (about 866 MiB).
- Actual runtime: CPython 3.13.14, CPU Torch 2.11.0, Chronos Forecasting 2.3.2.

## Routed performance

| Horizon | Routed pooled MAE | Routed repository-macro MAE | Persistence repository-macro MAE | Routed skill |
|---:|---:|---:|---:|---:|
| 3 | 66.261 | 102.387 | 104.421 | +1.95% |
| 4 | 83.056 | 132.497 | 135.551 | +2.25% |
| 12 | 201.049 | 384.541 | 384.541 | 0.00% |

General per-repository score breakdowns are omitted from this aggregate-only publication. [Machine-readable route metrics](../../../ai-service/app/prediction-models/examples/td_mart_benchmarks/router_execution_aggregates.json) contain independently recomputed total pooled and macro MAE, not the private evaluator's per-method error contributions mislabeled as conditional MAE.

## Conclusion

The route executes on the real TD Mart population and avoids computing Chronos for origins with no selected Chronos horizons. It reproduces the same-population routing gains at horizons 3 and 4 while preserving persistence at horizon 12. The routing rule was chosen after inspecting the benchmark outcomes, so re-executing it on the same exposed population is not independent confirmation. This remains retrospective development evidence; no production behavior was changed and no general superiority claim is made.
