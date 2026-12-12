# Blind Benchmark: Chronos-2 vs Persistence

Run: `chronos2-blind-tsoukalas-e2-synthetic-2026-12-06`

Checkpoint: `amazon/chronos-2@29ec3766d36d6f73f0696f85560a422f50e8498c`

Evidence: fresh local inference; previous benchmark result files, reports, rankings and conclusions were not used by the run.

Publication derivative: point metrics were checked against the retained sealed outputs. General per-repository breakdowns and bootstrap intervals are excluded; see [publication notes](README.md). This publication is not a new blind run.

## Integrity and protocol

- Real data: 226 origin contexts, 678 endpoint joins, three repositories, horizons 3/4/12 measured revisions.
- Synthetic data: 96 sequences, six registered patterns, 512-point context, 90-step daily horizon, 16 sequences per pattern.
- Chronos variants: history-only, quality-aware, and quality-plus-activity. Persistence was generated from the same origin histories.
- Predictions were sealed before the target file was decoded and before large-increase, Java-WebSocket, and increasing-endpoint subgroup labels were assigned.
- No fitting, tuning, validation selection, or outcome-based model promotion was performed in the original inference run. The later routing rule was chosen after inspecting these outcomes.
- No inference failure or native whole-path fallback occurred in the real run.
- Fresh real inference: 87.38 seconds. Fresh synthetic inference: 12.52 seconds. Peak process RSS: 933,642,240 bytes (about 890 MiB).
- Runtime: CPython 3.13.14, CPU-only Torch 2.11.0, Chronos Forecasting 2.3.2, NumPy 2.4.4, Transformers 4.57.6.
- Real historical contexts ranged from 12 to 90 measured observations (mean 59.20); synthetic contexts were exactly 512 daily observations.

Primary MAE is equal-repository macro MAE. Pooled MAE, RMSE, upper-median AE and direction metrics are calculated over endpoint rows. Skill is `1 - Chronos macro MAE / Persistence macro MAE`; positive values favor Chronos. Upper median is `sorted(absolute_errors)[n//2]`, retaining the original evaluator's convention. Bootstrap intervals are withheld because the original evaluator did not aggregate within-cluster errors correctly; this does not change the independently verified point metrics.

## 1. Large debt increases

Eligibility was assigned after sealing as:

`actual_delta >= 0.10 * max(1 minute, origin-known historical mean debt)`.

| Horizon | n / repositories | Model | Pooled MAE | Repository-macro MAE | RMSE | Upper-median AE | Skill | Directional accuracy | 80% coverage |
|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 3 | 8 / 2 | Persistence | 301.250 | 277.500 | 306.737 | 314.000 | 0.00% | 0.0% | — |
| 3 | 8 / 2 | Chronos history | 289.177 | 254.013 | 299.433 | 306.378 | **+8.46%** | 62.5% | 12.5% |
| 3 | 8 / 2 | Chronos quality | 299.081 | 260.503 | 309.501 | 312.492 | **+6.13%** | 62.5% | 12.5% |
| 3 | 8 / 2 | Chronos quality + activity | 304.261 | 266.148 | 314.037 | 315.897 | **+4.09%** | 50.0% | 12.5% |
| 4 | 12 / 2 | Persistence | 312.917 | 302.250 | 318.850 | 309.000 | 0.00% | 0.0% | — |
| 4 | 12 / 2 | Chronos history | 310.540 | 295.152 | 320.281 | 298.228 | **+2.35%** | 50.0% | 8.3% |
| 4 | 12 / 2 | Chronos quality | 315.292 | 295.469 | 325.806 | 296.790 | **+2.24%** | 41.7% | 8.3% |
| 4 | 12 / 2 | Chronos quality + activity | 321.580 | 301.173 | 331.428 | 320.830 | **+0.36%** | 41.7% | 8.3% |
| 12 | 37 / 3 | Persistence | 445.270 | 383.787 | 469.556 | 419.000 | 0.00% | 0.0% | — |
| 12 | 37 / 3 | Chronos history | 486.166 | 358.574 | 528.745 | 503.626 | **+6.57%** | 35.1% | 32.4% |
| 12 | 37 / 3 | Chronos quality | 488.054 | **330.439** | 529.604 | 494.038 | **+13.90%** | 27.0% | 21.6% |
| 12 | 37 / 3 | Chronos quality + activity | 514.533 | 357.233 | 553.957 | 557.930 | **+6.92%** | 18.9% | 21.6% |

These are very small, dependent subgroup samples. They do not support general model superiority. The 12-step quality result is the best repository-macro result in this scenario, but its pooled MAE is worse than persistence (488.054 vs 445.270), illustrating aggregation sensitivity.

## 2. Java-WebSocket

| Horizon | n | Model | Pooled / macro MAE | RMSE | Upper-median AE | Skill | Directional accuracy | 80% coverage |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 3 | 21 | Persistence | 183.952 | 296.244 | 121.000 | 0.00% | 0.0% | — |
| 3 | 21 | Chronos history | 180.271 | 305.508 | 101.242 | **+2.00%** | 71.4% | 66.7% |
| 3 | 21 | Chronos quality | 179.386 | 302.567 | 107.660 | **+2.48%** | 71.4% | 66.7% |
| 3 | 21 | Chronos quality + activity | **177.852** | 300.276 | 110.700 | **+3.32%** | 76.2% | 66.7% |
| 4 | 21 | Persistence | 244.857 | 359.488 | 176.000 | 0.00% | 0.0% | — |
| 4 | 21 | Chronos history | 240.985 | 383.200 | 151.321 | **+1.58%** | 71.4% | 52.4% |
| 4 | 21 | Chronos quality | 236.982 | 379.582 | 123.711 | **+3.22%** | 71.4% | 52.4% |
| 4 | 21 | Chronos quality + activity | **235.696** | 376.200 | 110.145 | **+3.74%** | 71.4% | 52.4% |

This is one repository, so the cluster bootstrap has one cluster and is not a meaningful estimate of cross-repository uncertainty. Chronos wins these narrow Java-WebSocket comparisons on macro and pooled MAE, but the result is repository-specific and cannot establish general superiority.

## 3. All increasing endpoints at horizon 12

There were 150 increasing endpoints across three repositories.

| Model | Pooled MAE | Repository-macro MAE | RMSE | Upper-median AE | Skill | Directional accuracy | Increase F1 | 80% coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Persistence | 158.333 | 234.703 | 243.708 | 79.000 | 0.00% | 0.0% | 0.000 | — |
| Chronos history | **184.921** | 199.353 | 281.622 | 101.565 | **+15.06%** | 60.7% | **0.755** | 75.3% |
| Chronos quality | **175.600** | **166.372** | 277.000 | 86.579 | **+29.11%** | 57.3% | **0.729** | 70.0% |
| Chronos quality + activity | **180.414** | 184.060 | 287.835 | 80.500 | **+21.58%** | 49.3% | 0.661 | 70.7% |

The quality-aware Chronos variant wins the repository-macro comparison, but persistence has lower pooled MAE and lower RMSE. The repository-macro gain is heavily influenced by one Java-WebSocket increasing endpoint. This selected-subgroup aggregation must not be promoted as general superiority. General per-repository score breakdowns are intentionally omitted from this publication.

## 4. Synthetic predictable sequences

The synthetic set contains 16 separately generated sequences per pattern, each with 512 historical points and a 90-point forecast. Point metrics below were independently recomputed from the sealed predictions. No uncertainty intervals are published here.

| Pattern | Points / sequences | Persistence MAE | Chronos-2 MAE | Skill | RMSE persistence / Chronos |
|---|---:|---:|---:|---:|---:|
| Flat | 1,440 / 16 | 0.0000 | 0.0000 | undefined; persistence exact | 0.0000 / 0.0000 |
| Linear decrease | 1,440 / 16 | 5.1151 | 0.5847 | **+88.57%** | 11.5944 / 1.2663 |
| Linear increase | 1,440 / 16 | 53.3677 | 1.5270 | **+97.14%** | 67.2712 / 2.0844 |
| Repeating pulse | 1,440 / 16 | 38.4278 | 0.4369 | **+98.86%** | 61.1191 / 0.5462 |
| Seasonal | 1,440 / 16 | 39.8877 | 0.4293 | **+98.92%** | 54.6417 / 0.5894 |
| Trend + seasonal | 1,440 / 16 | 81.7790 | 3.1819 | **+96.11%** | 100.7181 / 4.2543 |

Chronos-2 strongly wins the controlled predictable patterns and is essentially exact on the flat pattern within floating-point error. This demonstrates that the implementation can extrapolate these synthetic structures; it does not establish transfer to technical-debt histories. The synthetic patterns are deterministic, clean, and generated from known continuation rules, unlike the irregular retrospective repository data.

## Efficient routing result

The separately implemented route policy `java-websocket-h3-h4-chronos-quality-activity-v1` uses only pre-forecast repository identity and requested horizon. It calls Chronos quality+activity for Java-WebSocket at horizons 3/4 and persistence everywhere else.

| Horizon | Routed MAE | Persistence MAE | Routed skill | Chronos calls / total origins |
|---:|---:|---:|---:|---:|
| 3 | 102.387 macro / 66.261 pooled | 104.421 macro / 66.827 pooled | +1.95% macro | 21 / 226 |
| 4 | 132.497 macro / 83.056 pooled | 135.551 macro / 83.907 pooled | +2.25% macro | 21 / 226 |
| 12 | 384.541 macro / 201.049 pooled | 384.541 macro / 201.049 pooled | 0.00% | 0 / 226 |

This is a post-hoc efficiency policy, not a claim of general model superiority or a preregistered independent win. The [routing implementation and six unit tests](../../../ai-service/app/prediction-models/examples/td_mart_benchmarks/README.md) share one call across selected horizons. Exceptions during selected Chronos execution fall back to persistence without evaluating another neural variant. A missing adapter remains a caller error.

## Overall findings

### Primary winners by repository-macro MAE

| Scenario | Primary winner from this fresh run | Important qualification |
|---|---|---|
| Large increases, horizon 3 | Chronos history | 8 endpoints / 2 repositories |
| Large increases, horizon 4 | Chronos history | 12 endpoints / 2 repositories; quality is nearly tied |
| Large increases, horizon 12 | Chronos quality | Persistence still wins pooled MAE and RMSE |
| Java-WebSocket, horizon 3 | Chronos quality + activity | One repository only; persistence has lower RMSE |
| Java-WebSocket, horizon 4 | Chronos quality + activity | One repository only; persistence has lower RMSE |
| All increases, horizon 12 | Chronos quality | Persistence wins pooled MAE and RMSE; macro gain is cluster-sensitive |
| Synthetic flat | Persistence | Exact constant-sequence baseline |
| Other synthetic patterns | Chronos-2 | Controlled predictable patterns, not real-data evidence |

1. **No single winner exists across all requested scenarios.** Persistence remains the reference for full-population real-data behavior, while Chronos wins the narrow Java-WebSocket and increasing-debt repository-macro subgroups.
2. **Large increases favor Chronos on repository-macro MAE**, but support is only 8, 12, and 37 endpoints, with 2–3 repository clusters. The result is not a general forecast claim.
3. **Quality-aware Chronos is the best 12-step increasing-subgroup macro variant**, but loses pooled MAE and is sensitive to one Java-WebSocket endpoint.
4. **Synthetic predictable patterns strongly favor Chronos-2**, showing capability under controlled temporal regularity. This does not resolve the real-data performance result.
5. Native intervals are uncalibrated. Coverage is often low in large-increase scenarios and is not directly comparable with persistence, which has no probabilistic interval output.
6. Runtime was successful and resource-bounded; the unfavorable or favorable results are predictive findings, not infrastructure failures.

## Limitations

- The real population is retrospective and exposed; it is not unseen-project confirmation.
- Horizons are measured revisions, not calendar days.
- There are only three repositories, and several requested scenarios have one or two eligible repository clusters.
- Bootstrap intervals with one to three clusters are descriptive and cannot support ordinary generalization claims.
- Synthetic results are controlled stress tests, not evidence of real-world technical-debt forecasting performance.
- Native q10/q90 intervals were not independently calibrated.
- The benchmark does not authorize a production change or invalidate persistence as the operational reference.

## Artifact verification

- Registration was written before target decoding.
- Fresh prediction seal: `847d98321661ca8a23e530f4769863e620b047db9c23fde454d2c559da0efeb9`.
- Publication verification confirmed source hashes, explicit 3/4/12 forecast identity, and independent recomputation of real and synthetic point metrics. Source hashes and the limited publication scope are recorded in [provenance](../../../ai-service/app/prediction-models/examples/td_mart_benchmarks/provenance.json). This does not certify a prospective blind holdout.
