# CFamily native archives and file-risk snapshots

`native.cfamily.archive.v2` is an additive offline lane. Existing
`native.project.archive.v1`, legacy registrations and historical artifacts are
not migrated. No build, scanner, network collection or entitlement bypass occurs.

```bash
python3 -m prediction.forecasting_mvp persistence-ingest-cfamily \
  --index /exports/index.json --archive /exports/payloads --git /sources/project \
  --target native_sqale_index_minutes --out /registry/cfamily-sqale
python3 -m prediction.forecasting_mvp persistence-verify --bundle /registry/cfamily-sqale
python3 -m prediction.forecasting_mvp persistence-serve --registry /registry
```

## Contract

Index fields are `version`, `source`, `registration`, `domain`, `horizons`,
`entries`. The provenance/registration/clock/horizon contracts match the
[native project lane](NATIVE_PROJECT.md), except declared analyzer language is
`["cpp"]`. C and C++ inventory may coexist; measured NCLOC remains shared cpp.
The source format is `persistence.observations.cfamily.v1`, served in a verified
`persistence.presentation.v2` bundle. Full executable synthetic envelopes are
in `tests/test_cfamily_native.py`.

Each entry carries project/analysis/revision/tree, state/execution/availability/
retrieval clocks and raw UTF-8 SHA-256 references for exactly `measures`,
`inventory`, `coverage`, `files`, `scanner`, `ce`, `build`, `entitlement`,
`findings`, `graph`. All payloads repeat those four identity bindings. Duplicate
JSON keys, unsafe paths, byte tampering, stale trees/revisions, incomplete Git
lineage/inventory and scoped symlink/submodule source are rejected.

The complete analyzer domain requires Standard remediation-minute semantics,
cpp plugin identity/version/binary hash, rules, scanner/runtime/dependency/
suppression/scope hashes, and one explicit mode:

* `cfamily_compilation_database`: complete raw hash-bound database and normalized
  commands/includes/defines/flags; expected units come from the whole database.
* `cfamily_autoconfig`: successful hash-bound config and result evidence; scoped
  non-header sources are required. Included headers remain analyzer-reported.

Inventory lists all Git paths, reviewed paths, scoped non-header `source_files`
and ambiguous `headers`. Coverage explicitly reports required TUs and included
headers. Uncompiled/unincluded paths remain outside analyzer scope. Missing
required scope/context, scanner failure or unsuccessful/mismatched CE blocks
publication. Scanner task, CE task, analysis and project must agree.

Entitlement requires licensed Server Developer edition or higher, explicit
CFamily entitlement, matching cpp plugin/version and license-evidence SHA-256.
Community Build is not entitlement. These are hash-bound operator claims, not
independent license authentication. No local entitlement has been verified.

Project targets remain `native_sqale_index_minutes` (sqale_index) and
`native_total_principal_minutes` (sqale_index plus standard reliability/security
remediation efforts when all exist). Units are `estimated_remediation_minutes`.
Missing values remain missing. MQR aliases/conversions, file debt sums and
language debt attribution are forbidden. Persistence is unchanged: repeat the
latest eligible project stock, zero projected change, null intervals.

File evidence is optional: an empty file list means unavailable. A nonempty
snapshot must cover every analyzed TU and included header, have complete
pagination, all three standard effort fields with explicit null missingness,
units, matching scope status, snapshot time and per-file payload digest.
Each file's provenance binds project, analysis, revision, tree and snapshot.
No values are inferred from project totals.

## Verified GET-only view

`GET /api/mvp/v1/bundles/{bundle}/repositories/{repository}/file-risk` re-verifies
the bundle and returns snapshots, or `UNAVAILABLE` for absent file data. The
dashboard labels path, units, provenance and snapshot. File snapshots remain
separate from project SQALE/principal, are never summed and are not forecasts.
Analysis/findings/graph/coverage/missingness remain distinct evidence sections;
cold-start review order is non-probabilistic.

Build-free standalone evidence is published separately from native bundles with
`cfamily-publish-analysis`. It is available through
`GET /api/mvp/v1/cfamily-analysis` or
`GET /api/mvp/v1/cfamily-analysis/{repository}` and is never presented as
Sonar debt, project principal or a file forecast.

| Capability | Status | Evidence / limitation |
| --- | --- | --- |
| Offline archive/persistence/API path | SUPPORTED | Synthetic fixtures and compatibility tests |
| File provenance, hash/pagination/completeness gates | SUPPORTED | Synthetic complete/partial/tampered cases |
| Project-only input with absent file measures | SUPPORTED | Explicit unavailable view |
| Standalone preliminary API separation | SUPPORTED | Hash-bound artifact and GET-only route tests |
| Genuine licensed CFamily evidence | BLOCKED_LICENSE | No local entitlement, plugin or real export; no purchase/trial requested |
| Genuine build/scanner/live Sonar execution | BLOCKED_LICENSE | No entitled server configured; no scanner/build-wrapper acquisition or execution |
| Genuine file risk or forecast accuracy | NOT_TESTED | Synthetic software proof only |

```bash
python3 -m pytest -q tests/test_cfamily_analysis.py tests/test_cfamily_native.py \
  tests/test_cfamily_api.py tests/test_native_project_persistence.py \
  tests/test_persistence_api.py tests/test_multilanguage_foundation.py \
  tests/test_multilanguage_preflight.py tests/test_production_scope_readiness.py \
  tests/test_persistence_flow.py
```
