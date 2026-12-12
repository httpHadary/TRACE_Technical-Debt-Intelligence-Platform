# Chronos-2

Chronos-2 is the forecasting model selected for continued work in the TRACE AI-service workflow. This records a **development focus**, not a production promotion: in the matched historical comparisons documented here, persistence has lower full-population error. Keep persistence as the reference baseline and do not change production forecasting behavior on the strength of these retrospective results.

## Contents

- [Model card and upstream references](MODEL_CARD.md)
- [Data-engineer handoff and proposed service contract](DATA_ENGINEER_HANDOFF.md)
- [Historical total-principal E2 results](E2_TOTAL_PRINCIPAL_RESULTS.md)
- [Separate maintainability-only results](MAINTAINABILITY_RESULTS.md)

## Evidence boundaries

Two different historical studies are described. The maintainability-only study used 30/60/90-day endpoints; the total-principal E2 study used 3/4/12 **measured-revision** horizons. Their targets, populations, and clocks differ, so their metrics must not be pooled. Both are retrospective evidence from already exposed projects, not newly reproduced experiments or proof of future production performance.

The root-level total-principal source report already present in this repository is linked for traceability:

- [Chronos-2 total-principal report](../../../ai-service/app/prediction-models/docs/CHRONOS2_TOTAL_PRINCIPAL_KAGGLE_RESULTS_REPORT.md)

This folder intentionally contains documentation and aggregate results only. It does not contain source datasets, row-level labels, raw forecast paths, model weights, private audit bundles, credentials, or local filesystem paths.
