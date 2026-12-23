# TD Mart aggregate artifacts and research router

See the [benchmark report index](../../../../../documentations/ai-service/benchmarks/README.md).

## Contents

| File | Purpose |
|---|---|
| `benchmark_aggregates.json` | Real scenario/model aggregates and separate controlled-synthetic aggregates; no row-level outputs or general per-repository score breakdowns. |
| `router_execution_aggregates.json` | Independently recomputed routed and baseline pooled/macro MAE, endpoint counts, and original runtime. |
| `provenance.json` | Original evidence hashes, declared timing, model configuration, and eligibility. This is not the original registration or a new prediction seal. |
| [`router.py`](../../../benchmarks/router.py) | Research-only selection using repository identity and measured-revision horizon. |
| [`test_router.py`](../../../../tests/benchmarks/test_router.py) | Six data-free unit tests using injected mocks; no model download or inference. |

The original evaluator's upper-median convention is explicitly named in JSON.
Bootstrap fields are excluded for the reason documented in the report index.
Runtime 87.38 s covers all three real Chronos configurations, not history-only
alone; peak RSS belongs to that whole benchmark process. Router time excludes
model initialization and is not an end-to-end latency benchmark.

## Run the router tests

From the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover \
  -s ai-service/tests/benchmarks \
  -p 'test_router.py' -v
```

## Integration boundary

This is a reference policy, not a production service integration. Persistence
routes require only `repository_id` and nonempty origin-known `past_values`.
For selected Chronos routes, supply the existing total-principal adapter and its
forecast function, or install that adapter separately. The default lazy import
is `td360_chronos2_principal.model.forecast`; this publication does **not** bundle
that package, the private data, the model, or a complete inference environment.

Call `forecast_origin(request, (3, 4, 12), adapter, chronos_forecast_fn=forecast)`
to share one neural call across the selected horizons. The injected forecast
function receives `(adapter, request, 'chronos_quality_activity')` and returns
`(outputs, path_metadata)`. Each output must contain `horizon_revision_steps`,
`prediction`, `raw_prediction`, `signed_delta`, and `status`. The actual adapter
also requires its full origin-known covariate request contract, summarized in
`provenance.json`; the minimal mock requests are not real inference inputs.

Java-WebSocket horizons 3/4 select Chronos quality+activity; all other cases
select persistence without importing or invoking Chronos. The selected adapter
generates its registered 12-step path, but its horizon-12 endpoint is not used by
the router. Exceptions during the selected forecast call or output parsing use
typed persistence fallback. The orchestration integration also records an explicit
persistence fallback when no Chronos adapter is configured. These tests check
routing, not native model accuracy.

The policy was chosen after inspecting benchmark outcomes. The actual adapter
execution is same-population research evidence, not prospective validation.
Persistence remains the operational reference; no production promotion is made.
