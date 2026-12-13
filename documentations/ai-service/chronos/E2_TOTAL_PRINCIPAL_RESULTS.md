# Historical Chronos-2 vs persistence: total-principal E2

**Evidence label:** historical returned E2 audit, dated 2026-10-29. These are reported historical results, not a new rerun in this documentation task.

## Study definition

The target was SonarQube total principal: maintainability + reliability + security estimated remediation minutes. This is not observed developer labor, all technical debt, or architectural risk. The study used 226 origins and 678 endpoints across Commons IO, Java-WebSocket, and Retrofit. Each method was evaluated on the same population.

Horizons were **3, 4, and 12 distinct measured revisions ahead**. They are not calendar days/weeks and need not be consecutive commits. The repositories were already exposed in development research. Results are retrospective and do not establish unseen-project generalization or historical operational availability of every feature.

MAE below is equal-repository macro MAE in estimated remediation minutes. Skill is relative reduction in error versus persistence; positive favors Chronos-2, negative favors persistence.

## Full-population result

| Horizon (measured revisions) | Origins | Persistence MAE | Chronos-2 history-only MAE | Chronos skill |
|---:|---:|---:|---:|---:|
| 3 | 226 | 104.421 | 112.585 | −7.82% |
| 4 | 226 | 135.551 | 146.932 | −8.40% |
| 12 | 226 | 384.541 | 417.565 | −8.59% |

Persistence won all three full-population comparisons. The historical quality-informed and quality-plus-activity Chronos variants also had higher full-population MAE than persistence at every horizon. They are secondary ablations, not the primary history-only comparison.

| Secondary Chronos variant | 3-step MAE / skill | 4-step MAE / skill | 12-step MAE / skill |
|---|---:|---:|---:|
| Quality/coupling covariates | 108.976 / −4.36% | 140.819 / −3.89% | 427.071 / −11.06% |
| Quality/coupling + activity | 108.981 / −4.37% | 141.845 / −4.64% | 436.928 / −13.62% |

## Scenario comparisons

### Changed and stable endpoints

| Horizon | Changed n | Persistence changed MAE | Chronos changed MAE | Stable n | Persistence stable MAE | Chronos stable MAE |
|---:|---:|---:|---:|---:|---:|---:|
| 3 | 199 | 111.200 | 118.507 | 27 | 0.000 | 21.853 |
| 4 | 209 | 140.788 | 151.506 | 17 | 0.000 | 29.428 |
| 12 | 224 | 384.975 | 417.933 | 2 | 0.000 | 43.686 |

Changed-scenario errors are repository-macro; stable-scenario errors are pooled within the subgroup. Chronos predicted nonzero endpoint movement for every case. The 12-step stable subgroup is only two cases and should not support a broad conclusion.

### Actual increase and decrease subgroups

| Direction | Horizon | n | Persistence MAE | Chronos MAE | Chronos skill |
|---|---:|---:|---:|---:|---:|
| Increase | 3 | 135 | 74.494 | 77.968 | −4.66% |
| Increase | 4 | 140 | 86.974 | 89.383 | −2.77% |
| Increase | 12 | 150 | 234.703 | 199.353 | **+15.06%** |
| Decrease | 3 | 64 | 149.963 | 167.537 | −11.72% |
| Decrease | 4 | 69 | 160.577 | 186.436 | −16.10% |
| Decrease | 12 | 74 | 323.990 | 388.622 | −19.95% |

Direction subgroup MAE is repository-macro. Chronos had an increase-subgroup advantage at 12 revisions, but was worse on decreases at every horizon and still lost on the full population. Point-forecast signs are not calibrated increase/decrease probabilities.

### By repository

| Repository | Horizon | Persistence MAE | Chronos MAE | Winner |
|---|---:|---:|---:|---|
| Commons IO | 3 | 47.728 | 58.129 | Persistence |
| Commons IO | 4 | 57.679 | 72.376 | Persistence |
| Commons IO | 12 | 104.160 | 132.007 | Persistence |
| Java-WebSocket | 3 | 183.952 | 180.271 | Chronos-2 |
| Java-WebSocket | 4 | 244.857 | 240.985 | Chronos-2 |
| Java-WebSocket | 12 | 752.905 | 766.381 | Persistence |
| Retrofit | 3 | 81.581 | 99.355 | Persistence |
| Retrofit | 4 | 104.116 | 127.435 | Persistence |
| Retrofit | 12 | 296.558 | 354.307 | Persistence |

Chronos modestly won on Java-WebSocket at 3 and 4 revisions. Persistence won the other repository comparisons and all three repositories at 12 revisions.

## Probabilistic forecasts

Chronos-2's native q10/q90 intervals were not calibrated. For the history-only variant, nominal 80% pooled coverage was 78.76%, 75.22%, and 74.34% at 3/4/12 revisions; equal-repository macro coverage was 75.33%, 67.83%, and 57.99%. Coverage degraded at longer horizons. Persistence was evaluated as a point forecast, so this is not a like-for-like interval comparison and does not establish production interval reliability.

## Interpretation

**Decision:** keep persistence as the measured reference; continue Chronos-2 adapter/workflow work as the requested model focus, without claiming overall superiority or promoting it to production. The history-only model had a favorable increase subgroup at 12 revisions and modest Java-WebSocket wins at 3/4 revisions; neither reverses its full-population losses or its worse decrease-subgroup results.

No confidence interval or real-world significance claim was made from the three already-exposed repository families. The study clock is revision-based, not a substitute for exact 30/60/90-day forecasting. Refer to the [historical root report](../../../ai-service/app/prediction-models/docs/CHRONOS2_TOTAL_PRINCIPAL_KAGGLE_RESULTS_REPORT.md) for the full record and verification summary. Raw inputs, row-level targets, individual predictions, and private audit artifacts are intentionally not copied here.
