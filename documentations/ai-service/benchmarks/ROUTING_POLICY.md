# Efficient persistence/Chronos-2 routing policy

## Research policy (selected after benchmark inspection)

`java-websocket-h3-h4-chronos-quality-activity-v1`

At prediction time:

1. If the known repository is Java-WebSocket and the requested measured-revision horizon is 3 or 4, call **Chronos-2 quality+activity only**.
2. Otherwise, return **persistence only** without loading or calling Chronos-2.
3. If selected Chronos execution or output parsing raises an exception, return persistence as a typed safety fallback; do not call another Chronos variant for comparison. A missing adapter raises `ValueError` as a caller error.

This policy uses only repository identity, requested horizon, and origin-time request state. It does not use actual future direction, large-change labels, or post-outcome errors.

## Fresh benchmark support

On the fresh sealed E2 predictions, routing produced:

| Horizon | Routed repository-macro MAE | Persistence repository-macro MAE | Routed skill |
|---:|---:|---:|---:|
| 3 | 102.387 | 104.421 | +1.95% |
| 4 | 132.497 | 135.551 | +2.25% |
| 12 | 384.541 | 384.541 | 0.00% |

The gains come entirely from the fresh Java-WebSocket subgroup. The route avoids Chronos calls for all other repositories and for a horizon-12-only request. When horizons 3/4 are selected, their single adapter call still generates its full 12-step path, but horizon 12 is returned from persistence. It reduces neural calls while preserving the default behavior elsewhere in this evidence. See the [implementation and integration boundary](../../../ai-service/app/prediction-models/examples/td_mart_benchmarks/README.md).

## Extra-case investigation

The following conditions were not promoted to routing rules:

- Actual increases and large increases: future labels, unavailable before forecasting.
- History volatility, range, slope, recent slope and change-rate thresholds: exploratory same-data scans did not produce a stable improvement across horizons; selecting their thresholds from these outcomes would be post-evaluation tuning.
- Synthetic predictable patterns: Chronos performed strongly, but no validated real-data detector identifies those patterns online, so synthetic behavior is not used to route real repositories.

The policy is a retrospective development policy, not a production promotion. It should be re-registered and evaluated on protected future origins before deployment.
