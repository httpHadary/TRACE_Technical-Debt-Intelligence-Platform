# TD Mart forecasting benchmarks

Research evidence for **persistence versus Chronos-2**, with a separate
single-model routing experiment. No production configuration is changed.

## Reports

- [Two-model benchmark](TD_MART_TWO_MODEL_BENCHMARK.md): primary history-only
  comparison, full population and requested scenarios.
- [Blind-run report](BLIND_BENCHMARK_REPORT.md): history-only, quality, and
  quality-plus-activity configurations; real and synthetic results kept separate.
- [Routing policy](ROUTING_POLICY.md): origin-known routing conditions and
  excluded exploratory conditions.
- [Router execution](TD_MART_ROUTER_EXECUTION_REPORT.md): actual adapter execution
  on the same exposed population, not an independent holdout.
- [Aggregate artifacts and router tests](../../../ai-service/app/prediction-models/examples/td_mart_benchmarks/README.md):
  machine-readable metrics, source hashes, and research reference implementation.

## Headline finding

On 226 origins / 678 endpoints across three repositories, persistence has lower
full-population repository-macro MAE than Chronos-2 history-only at each of
3, 4 and 12 **measured revisions**. The narrow Java-WebSocket routing policy
improves same-population macro MAE by 1.95% / 2.25% at horizons 3 / 4, respectively;
it is a post-hoc research choice and needs protected future validation.

These are TD Mart total-principal E2 records, not the separate Tsoukalas weekly
28/56/91-day benchmark. The original blind-run identifier contains the word
`tsoukalas`; it is retained only as a provenance identifier.

## Publication and verification scope

Only aggregate results, source checksums, routing code and synthetic unit tests
are included. Raw requests, targets, per-origin predictions, general
per-repository score breakdowns, model weights, private review evidence and local
filesystem paths are excluded. Java-WebSocket remains an explicitly requested
repository-conditioned scenario, not evidence of cross-repository generalization.
No dataset or model license is replaced by this publication.

Before publication, an independent calculation from the retained sealed outputs
verified 36 real scenario/model records, 12 synthetic pattern/model records, and
all 678 routed endpoints. No inference was rerun for publication. The private
original evidence was left unchanged; the JSON files here are labeled derivatives.

Two reporting conventions are made explicit:

1. The original evaluator's `median_absolute_error` is the **upper median**
   (`sorted(errors)[n//2]`), not the average of the central pair for even samples.
   Published JSON renames this to `upper_median_absolute_error`.
2. Bootstrap intervals are withheld. The original evaluator overwrote individual
   within-repository errors instead of averaging them before resampling. This
   does not affect the independently verified point metrics. In any event, one
   to three repository clusters do not establish ordinary generalization claims.

The original benchmark sealed outputs before decoding targets in that run.
This publication and the later routing choice use already exposed results;
neither is a new blind validation. Local declared registration timestamps are
not independently timestamped attestations.
