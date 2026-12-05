# TD360 Tsoukalas forecasting records

This folder records the local Kaggle result for the Tsoukalas-style **change-v2** total-principal development study and summarizes the data contract for engineers. It contains aggregate results only; it is not a copy of the Kaggle output bundle or source dataset.

## Run status

| Study | Local evidence status | Forecast results |
|---|---|---|
| `tsoukalas-change-v2-development` | Returned Kaggle result archive found; CRC and all 28 manifest hashes verified locally | Completed exposed-development study; summary in [Kaggle results](KAGGLE_CHANGE_V2_RESULTS.md) |
| `tsoukalas-principal-v1-development` | Local readiness records only; uploaded=false and no training/results | No result to report; do not describe it as a completed Kaggle evaluation |

The change-v2 result is **retrospective development evidence**, not fresh confirmation: its final endpoints were already exposed in the earlier v1 study. Its horizons are 28/56/91 days (4/8/13 weeks), not exact 30/60/90-day endpoints.

## Publication boundary

Only aggregate results and methodological notes are recorded here. The source CSVs, fitted model objects, per-project metrics, predictions, request/label payloads, and private review evidence remain excluded. The source dataset record declares CC BY-NC-ND 2.0; the local approval record covers private Kaggle use and does not independently verify external rights or authorize a public data/model release.

See [data-engineer notes and limitations](KAGGLE_CHANGE_V2_RESULTS.md#data-and-engineering-notes) for target and input semantics.
