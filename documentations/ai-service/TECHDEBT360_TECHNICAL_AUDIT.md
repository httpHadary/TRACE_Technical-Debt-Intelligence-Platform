# TechDebt360 technical audit

December 13, 2026

The published TechDebt360 build supports offline measurement, persistence forecasts, and actual-versus-predicted reporting. Historical file-risk output has release-blocking evidence errors on that build. The risk and total-principal fixes have since merged into TRACE `dev`. The tests and audit findings below distinguish those revisions. [Published TechDebt360 at `77d3e87`](https://github.com/FadyYosry77/TechDebt360-MVP/tree/77d3e877439a02a0a1b1fbf886bbb2b62fe93e45) · [TRACE `dev` at `6e0e708`](https://github.com/httpHadary/TRACE_Technical-Debt-Intelligence-Platform/tree/6e0e7086da0af5aa8e15702ff452c2a2be46c2d9)

## Verified behavior

- On published TechDebt360, real Git and loopback HTTP with a simulated Sonar server and scanner produced a verified 90-day module SQALE change of −15 minutes. An incomplete production-file inventory blocked publication. Editing a normalized export caused verification to fail.
- A separate repository fixture summed 40 maintainability, 30 reliability, and 10 security minutes to 80. An actual of 70 produced −10 minutes of measured change and +10 minutes of signed forecast error. Supplying actuals left the prediction seal unchanged. A missing component made the forecast unavailable.
- Chrome rendered the forecast and exact elapsed-day label at desktop and mobile widths. Loopback API checks returned 403 for a nonlocal Host and 405 for a mutation request. No production analyzer, OAuth exchange, or new neural inference was used in the audit.
- All 2,281 tests passed on published TechDebt360. The independent scenarios still found the historical risk and legacy dataset errors below.
- On merged TRACE `dev`, 140 focused Python tests and the Node dashboard state check passed. The focused run covered file risk, risk entry points, SATD, orchestration, and native project persistence.

## Findings and priorities

| Severity | Finding and evidence | Recommended action |
| --- | --- | --- |
| High | **Published historical risk uses future commits and measurements.** Appending 16 commits changed the same historical file from Low to High. An export tagged with a later revision introduced a file absent from the origin tree. The published code starts activity at checkout HEAD and unions export paths with the Git tree. On merged TRACE `dev`, rerunning the scenario kept the historical bundle ID and 90-day commit count stable, rejected the future path, and left the mismatched measure null. | Require immutable revision, tree, and analysis binding in every release lane. Keep the appended-commit and wrong-revision cases as release tests. |
| High | **Legacy project datasets can leak future evidence and mislabel horizons.** A January 15 row selected January 17 Sonar data. With a missing weekly join, `week_04` became the one-week target for `week_01`. Changing only future issue survival also changed a field in the legacy origin feature export. These scenarios exercised the legacy producers. | Enforce time-of-availability and exact endpoint joins. Keep post-origin issue counts in label tables and verify origin features stay stable when only future inputs change. |
| High | **TRACE’s data mart and prediction path handle unknown principal components differently.** A missing reliability measure was treated as zero in the mart. A synthetic 3-step target was marked observed at 15 minutes with 10 maintainability minutes and 5 security minutes. The same unknown component made the MVP stock unavailable. The merged target guard requires `native_total_principal_minutes` at the integrated entry point. | Carry observed zero and unknown as distinct states across collection, label status, and the prediction request. Add a mart-to-forecast contract test. |
| High | **Chronos-2 with SATD remains a planned workflow.** TRACE’s rule-based SATD stage recognized genuine workaround text and an ordinary screenshot TODO as candidates. Its evidence left the persistence forecast unchanged. Neither this scenario nor the historical Chronos benchmark establishes gains from SATD covariates. | Treat candidate annotations as independent evidence. Register and evaluate target-only and SATD-covariate variants on identical, repository-held-out origins with explicit clock, availability and calibration gates. |
| Medium | **Published dashboard selection can show stale evidence.** Switching to a different repository and language changed the file table but retained the old detail card and filters. The published descending debt sort also placed missing debt ahead of measured values. TRACE’s merged dashboard branch includes regression checks for bundle switching and stale responses. | Keep multi-bundle browser checks and explicit null-last ordering for debt ranking. |
| Medium | **Published optional classifier handling can misstate coverage.** A brace inside a block comment truncated the method body. An injected failure in every method returned `OBSERVED` with no predictions. | Use parser-owned source ranges and distinguish an observed negative from unavailable, failed, or partial inference. Keep model warnings outside the priority calculation. |
| Medium | **Published file-risk reads scale with export and registry size.** The importer hashed the entire measures export once per row. The API reverified both bundles when one file list was requested. A corrupt unrelated risk bundle caused the healthy request to return 409. | Hash each export once and verify requested bundle identities independently. Measure import time, list latency and payload size with representative project sizes. |

[Merged risk PR #302](https://github.com/httpHadary/TRACE_Technical-Debt-Intelligence-Platform/pull/302) · [Merged total-principal PR #303](https://github.com/httpHadary/TRACE_Technical-Debt-Intelligence-Platform/pull/303) · [TRACE Git evidence code](../../ai-service/app/file_risk/core.py) · [TRACE principal construction](../../data-service/td_pipeline/td_pipeline.py)

## Forecasting evidence

The audit recomputed repository-macro MAE from 4,068 archived scored records. Each horizon used 226 matched endpoints across three repository families. Values are estimated remediation minutes.

| Measured revision steps | Persistence MAE | Best Chronos MAE | Chronos macro interval coverage range |
| --- | ---: | ---: | ---: |
| 3 | 104.42 | 108.98 | 73.11–75.33% |
| 4 | 135.55 | 140.82 | 66.39–67.83% |
| 12 | 384.54 | 417.57 | 50.06–57.99% |

At 12 measured revision steps, the median elapsed distance was 236 days. This retrospective cohort supports a persistence comparison for revision-step forecasts. Exact-day and unseen-project accuracy still need independent evaluation. [Historical total-principal study](chronos/E2_TOTAL_PRINCIPAL_RESULTS.md)

## Readiness decision

Use TRACE as an offline evidence and persistence prototype. Prioritize source-state integrity, explicit missing-value and clock contracts, and reproducible release verification before expanding the forecasting workflow. Gate any Chronos-2 or SATD-assisted promotion on fresh holdout evidence and calibrated reporting.
