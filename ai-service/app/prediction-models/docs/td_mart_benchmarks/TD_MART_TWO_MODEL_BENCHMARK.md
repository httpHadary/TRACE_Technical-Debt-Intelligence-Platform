# TD Mart two-model benchmark

**Models:** Persistence vs Chronos-2 history-only

**Dataset:** TD Mart total-principal E2 population

**Evidence:** fresh sealed Chronos-2 inference, independently verified

**Prediction seal:** `847d98321661ca8a23e530f4769863e620b047db9c23fde454d2c559da0efeb9`

This is the clean two-model view. The quality-aware and quality-plus-activity runs are additional Chronos configurations and are not treated as separate model families here. The efficient routed policy is reported separately below.

## Population and runtime

- 226 forecast origins and 678 endpoint joins.
- Repositories: Commons IO, Java-WebSocket and Retrofit.
- Horizons: 3, 4 and 12 measured revisions; these are not calendar days.
- Chronos context: 12–90 measured historical observations, mean 59.20.
- CPU runtime: CPython 3.13.14, Torch 2.11.0 CPU, Chronos Forecasting 2.3.2.
- Fresh real inference time across all three Chronos configurations: 87.38 seconds; whole-process peak RSS approximately 890 MiB. These are not history-only latency measurements.
- No Chronos inference failures or fallback paths.

## Full TD Mart population

Primary error is equal-repository macro MAE. Positive skill favors Chronos-2. RMSE and upper-median AE are pooled endpoint statistics. Upper median means the sorted error at zero-based index `n//2`, retaining the original evaluator's convention.

| Horizon | Persistence MAE | Chronos-2 MAE | Chronos skill | Persistence RMSE | Chronos RMSE | Persistence upper-median AE | Chronos upper-median AE |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 revisions | 104.421 | 112.585 | −7.82% | 142.851 | 150.276 | 20.000 | 37.123 |
| 4 revisions | 135.551 | 146.932 | −8.40% | 167.002 | 181.339 | 25.000 | 49.404 |
| 12 revisions | 384.541 | 417.565 | −8.59% | 349.504 | 389.344 | 79.000 | 112.960 |

Persistence wins the full population at every horizon, including pooled MAE:

| Horizon (revisions) | Persistence pooled MAE | Chronos-2 pooled MAE |
|---:|---:|---:|
| 3 | 66.827 | 77.323 |
| 4 | 83.907 | 98.519 |
| 12 | 201.049 | 233.249 |

## Requested scenario benchmarks

### Large debt increases

Definition: actual increase at least 10% of `max(1 minute, origin-known historical mean debt)`. This subgroup is assigned only after prediction sealing and is not a valid runtime routing signal.

| Horizon | n / repositories | Persistence macro MAE | Chronos macro MAE | Skill | Persistence pooled MAE | Chronos pooled MAE | Chronos directional accuracy |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 | 8 / 2 | 277.500 | 254.013 | **+8.46%** | 301.250 | 289.177 | 62.5% |
| 4 | 12 / 2 | 302.250 | 295.152 | **+2.35%** | 312.917 | 310.540 | 50.0% |
| 12 | 37 / 3 | 383.787 | 358.574 | **+6.57%** | 445.270 | 486.166 | 35.1% |

Chronos wins the repository-macro measure, but support is very small and pooled metrics do not always agree.

### Java-WebSocket

| Horizon | n | Persistence MAE | Chronos MAE | Skill | Persistence RMSE | Chronos RMSE | Chronos directional accuracy |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 | 21 | 183.952 | 180.271 | **+2.00%** | 296.244 | 305.508 | 71.4% |
| 4 | 21 | 244.857 | 240.985 | **+1.58%** | 359.488 | 383.200 | 71.4% |

Chronos wins MAE narrowly, but this is one repository and persistence has lower RMSE.

### All increasing endpoints at 12 revisions

| n / repositories | Persistence macro MAE | Chronos macro MAE | Skill | Persistence pooled MAE | Chronos pooled MAE | Chronos increase F1 |
|---:|---:|---:|---:|---:|---:|---:|
| 150 / 3 | 234.703 | **199.353** | **+15.06%** | **158.333** | 184.921 | 0.755 |

Chronos wins repository-macro MAE, while persistence wins pooled MAE and RMSE. The macro result is sensitive to one Java-WebSocket increasing endpoint.

## Efficient routed policy

The separate policy `java-websocket-h3-h4-chronos-quality-activity-v1` calls Chronos quality+activity only for Java-WebSocket at horizons 3/4 and uses persistence otherwise.

| Horizon | Routed macro MAE | Persistence macro MAE | Routed skill | Chronos-selected origin calls |
|---:|---:|---:|---:|---:|
| 3 | 102.387 | 104.421 | +1.95% | 21 / 226 |
| 4 | 132.497 | 135.551 | +2.25% | 21 / 226 |
| 12 | 384.541 | 384.541 | 0.00% | 0 / 226 |

The actual TD Mart route test completed with 678 endpoints, 42 Chronos-selected endpoint forecasts, 636 persistence forecasts, zero fallbacks, and target decoding after the route prediction seal. See [`TD_MART_ROUTER_EXECUTION_REPORT.md`](TD_MART_ROUTER_EXECUTION_REPORT.md).

## Decision and limits

For the broad TD Mart population, persistence is the better default. Chronos-2 is useful in selected retrospective subgroups, especially Java-WebSocket at 3/4 revisions and repository-macro increasing cases at 12 revisions. Those subgroup wins are not sufficient to claim general model superiority.

The benchmark is retrospective exposed evidence from three repositories, not unseen-project confirmation. Revision horizons are not calendar-day forecasts. Actual-increase subgroup labels use future outcomes and therefore cannot be used directly as production routing conditions; repository identity is origin-known. The efficient route uses only repository and requested horizon, but its rule was selected after inspecting these outcomes. The adapter execution repeats the same exposed population; it is not independent confirmation. Protected future validation is required before production use. See the [publication notes](README.md) for metric conventions and excluded uncertainty fields.
