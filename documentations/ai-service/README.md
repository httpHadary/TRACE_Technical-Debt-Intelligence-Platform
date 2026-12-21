# TRACE AI service

The offline MVP connects explicit analysis columns, independent SATD evidence,
and validated persistence observations. It does not scan production, query a
database, train a risk/remediation model, adjust effort using architecture, or
download neural weights.

The connected backend entry point is `POST /internal/analyses`. It runs the
LangGraph in `app/orchestration/orchestrator/graph.py`: TD mart collection and
file metrics are persisted first, followed by CodeCharta edges and graph counts.
The PostgreSQL writes use the normalized tables in the backend `V1__baseline`
migration. Model, SATD, architecture adjustment, and final assessment stages
are explicitly marked `SKIPPED` until their graph nodes are connected.

- [MVP quick start and request/result contract](MVP.md)
- [Preprocessing profiles and missingness](PREPROCESSING.md)
- [SATD extraction, CodeBERT and weekly integration](SATD.md)
- [Forecasting and optional research](FORECASTING.md)
- [Chronos handoff and historical results](chronos/README.md)
- [Benchmark reports and caveats](benchmarks/README.md)
- [Layout, migration and source provenance](MIGRATION.md)
- [Verification and environmental limitations](VERIFICATION.md)
- [TechDebt360 technical audit and TRACE follow-up](TECHDEBT360_TECHNICAL_AUDIT.md)

Existing [SATD operator guide](../SATD_Inference_Batch_Guide.md),
[TD pipeline guide](../TD_Pipeline_Documentation.md), and
[historical forecasting guides](../../ai-service/app/prediction-models/docs/MVP_REPOSITORY_INDEX.md)
remain available. Historical evidence is not rewritten as a new experiment.
