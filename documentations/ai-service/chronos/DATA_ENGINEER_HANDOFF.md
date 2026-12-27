# Data-engineer handoff: Chronos-2 forecasting

## Purpose and rollout status

Build the Chronos-2 adapter and data path as the selected **research/development workflow**. Keep persistence in the evaluation harness and compare both methods on the exact same eligible origins. Historical results favor persistence overall, so this handoff does not authorize enabling Chronos-2 as the default production forecast or changing existing production persistence behavior.

The historical E2 total-principal study concerns project-level SonarQube estimated remediation stock in minutes. It is not actual engineering labor, every form of technical debt, or a direct forecast of remediation completion.

## Run the Java-WebSocket shadow comparison

Set `TD_CHRONOS_BUILD=true`, `TD_CHRONOS_SHADOW_REPOSITORY` to the full owner/Java-WebSocket name, and `TD_CHRONOS_MODEL_HOST_DIR` to a read-only checkpoint directory. Rebuild the AI service and apply database migration V8. The adapter checks the local `amazon/chronos-2` configuration and safetensors against revision `29ec3766d36d6f73f0696f85560a422f50e8498c`. The application pulls no weights at runtime.

Run a fresh analysis of a revision measured in the branch's TD Mart. The service records up to 90 distinct native project observations from that run, ending at the exact requested revision. Each row supplies the SonarQube debt components and project-level covariates. The Git windows use commits available at each source snapshot. The database records when the assembled context became available to TRACE. Previously completed analyses need a new collection run to supply this context.

The internal repository forecast endpoint returns the served persistence row, with a `shadow_forecast` object for revision steps 3 and 4 on the configured repository. That object includes the selected and actual models, context ID, checkpoint identity when available, reference minutes from the same native project series, and missing-feature counts. Native quantiles are uncalibrated. A missing origin, insufficient history, or an unavailable feature series skips inference with an explicit reason. Adapter failure and native quantile crossings return a labeled persistence fallback for the shadow comparison. Skip and fallback rows are excluded from native accuracy measurements. Compare eligible origins against later distinct measured revisions from the same analysis scope.

The [candidate validation results](CANDIDATE_VALIDATION.md) cover Commons Validator, Commons Digester, and the historical Hive comparison.

## Input contract to implement

Use an explicit observation table or equivalent typed request. Minimum fields:

| Field | Requirement |
|---|---|
| `series_id` | Stable identifier for one independently measured project/target stream; do not merge projects or measurement domains into one series. |
| `origin_id` | Immutable forecast-origin identity, bound to the source revision and measurement record. |
| `source_revision` | Git commit/tree identity for the analyzed source state. |
| `measured_at` | Actual measurement timestamp and timezone/precision; do not substitute commit date for scan time. |
| `measurement_id` | Scanner/task/analysis identity linking the value to its originating analysis. |
| `measurement_domain` | Scanner and version, quality profile/rules, scope, and target definition. Domain changes must be explicit. |
| `target_name` | Versioned target; for the E2 reference study this was `total_principal`. |
| `target_value` | Observed analyzer-estimated remediation minutes. Unknown is missing, never silently converted to zero. |
| `source_status` | Complete, partial, failed, deleted, or otherwise ineligible observation status with a reason. |
| `as_of_available_at` | When each value or covariate became available to a real forecaster; needed to prevent historical leakage. |

The model-facing Chronos data should preserve the established series identity and ordered observed values. The upstream dataframe API uses series IDs, timestamps, targets, optional past covariates, and optional known-future covariates. For irregular revision histories, use a step-based native path unless a separate, validated calendar-grid transformation is intentionally introduced.

### E2 reference-study constraints

- Target: maintainability + reliability + security remediation estimates (minutes), as measured by SonarQube in the historical study.
- Eligible history: 12–90 actually measured distinct source states; no synthetic padding.
- Registered horizons: 3, 4, and 12 distinct measured revisions ahead—not days or necessarily consecutive commits.
- Primary Chronos variant: target history only. Quality and activity covariates were secondary historical ablations.
- The E2 evaluation population was 226 origins / 678 endpoints across Commons IO, Java-WebSocket, and Retrofit. Results are exposed retrospective diagnostics, not unseen-project confirmation.

Do not apply these study-specific eligibility thresholds as universal production requirements without a separately approved product contract.

## Covariates and missing data

Start with history-only inputs. The historical quality variant used seven past quality/coupling fields (`sonar_ncloc`, complexity, duplicated blocks, bugs, code smells, CK Ca, CK Ce); the activity variant added four 30/90-day commits/churn measures. Their historical availability at every forecast origin was **not established**. Do not include them in production or a new backtest until their source, event time, and `as_of_available_at` semantics are verified.

Never expose future target values or features computed from post-origin data. Preserve missing covariates as missing only where the selected library API supports the documented representation; do not invent zeros. Target history itself must be observed and validated. Deduplicate repeated measurements under a frozen, outcome-independent rule and record any conflicting repeat scans rather than selecting by future performance.

## Forecast response and persistence

For each request, persist an auditable response with at least:

- `series_id`, `origin_id`, `source_revision`, and the exact input-history identity/hash;
- model ID, immutable checkpoint revision, package/runtime lock identity, device, and request time;
- requested horizon unit and `prediction_length`;
- each horizon step's raw q10/q50/q90 values, unit, and any post-processing values;
- success/failure status, validation flags, and a typed fallback reason if a fallback is permitted;
- the matching persistence forecast for evaluation.

For parity with the historical debt-stock study, q50 was clipped to a non-negative value for its point forecast while raw model values and signed deltas were retained. Native q10/q90 intervals were reported as uncalibrated. Do not silently sort crossing quantiles, claim interval calibration, or treat point-forecast movement signs as calibrated direction probabilities. The study's specific whole-path quantile-crossing fallback was marked and intervals were omitted for fallback records; other inference failures were fatal. Revisit that policy explicitly before implementing a service API.

Keep output IDs deterministic (series + origin + horizon) so predictions join labels only after inference outputs have been sealed. Reject missing, duplicate, mismatched, or incomplete IDs; evaluate each method on identical cases.

## Evaluation and service gates

For every candidate run:

1. Freeze target, population, origin rules, horizons, checkpoint, runtime, and metrics before looking at evaluation outcomes.
2. Compare against persistence on identical origin/horizon IDs; also retain a simple rolling-mean reference where relevant.
3. Report repository-macro and pooled MAE with units, relative skill, per-repository results, and support counts.
4. Separate full population, changed/stable, increase/decrease, repository, and large-change results. Do not let a small favorable subgroup replace the full-population result.
5. For probabilistic outputs, report coverage, width, interval score, denominators, and calibration status. No calibrated uncertainty is established by the historical run.
6. Record failures, fallbacks, resource use, and model/runtime/data identities. Do not score failed or missing paths as if they were native model predictions.

Current historical gate outcome: persistence has lower full-population MAE at every registered E2 horizon. Continue Chronos-2 adapter development as requested, but keep results clearly labeled and require a new, properly scoped validation before any production promotion.

## Operational engineering checklist

- [ ] Freeze service request/response schema and target units.
- [ ] Bind every observation to immutable source revision and scanner analysis identity.
- [ ] Enforce as-of availability for target and covariates.
- [ ] Pin checkpoint, package, transitive dependencies, and device/runtime settings.
- [ ] Add synthetic tests for ordering, missingness, duplicates, non-finite values, ID joins, quantile order, and failure handling.
- [ ] Add an adapter smoke test that does not access production data.
- [ ] Run shadow comparisons with persistence and log identical case IDs.
- [ ] Gate production changes on new evidence and explicit engineering/product approval.
