# CFamily build-free analysis v2

This additive standard-library lane never builds, scans, clones, downloads or
contacts Sonar. Frozen suffix maps and scope hashes remain unchanged. Inventory
distinguishes C/C++ suffixes, but `.h` remains ambiguous and Sonar's shared `cpp`
NCLOC is never split into invented C and C++ measurements.

## Commands

```bash
python3 -m prediction.forecasting_multilanguage cfamily-inventory \
  --git /sources/project --revision FULL_GIT_SHA --root src \
  --output /outputs/inventory.json
python3 -m prediction.forecasting_multilanguage cfamily-analyze \
  --inventory /outputs/inventory.json --build /evidence/build.json \
  --coverage /evidence/coverage.json --cochange /evidence/cochange.json \
  --output /outputs/analysis.json
python3 -m prediction.forecasting_multilanguage cfamily-analyze-files \
  --source upload/main.cpp=/inputs/main.cpp \
  --source upload/api.h=/inputs/api.h \
  --repository-id uploaded-fixture --output /outputs/preliminary.json
python3 -m prediction.forecasting_multilanguage cfamily-publish-analysis \
  --analysis /outputs/preliminary.json --registry /registry
```

`cfamily-inventory` reads Git objects, never checkout code. The Python
`build_inventory(paths, content=...)` interface also supports standalone files.
Inventory paths must be canonical repository-relative POSIX paths. Outputs must
be new and outside source repositories.

Coverage input has `status`, `complete`, `translation_units`, `included_headers`
and `missing_context`. In Compilation Database mode required translation units
come from the complete database; in AutoConfig mode they are scoped non-header
sources. Headers count only when reported included by the analyzer. Uncompiled
sources and unincluded headers remain explicitly outside analyzer scope.
Missing required units/context or analyzer failures block completeness.

`read_compile_database()` retains raw bytes, command arguments, flags, includes,
defines and digests without executing them. Native admission replays those raw
bytes against the normalized command inventory. AutoConfig uses separate hashed
configuration/result payloads and successful status claims. Static CMake, Make,
Meson and Bazel readers retain hash-bound lexical metadata only; they do not
evaluate those build languages or claim to reproduce effective builds.

Dependencies carry explicit confidence (`RESOLVED`, `INFERRED`, `UNRESOLVED`, or
`UNKNOWN`). Local quoted includes are path-normalized against the inventory;
unmatched includes remain unresolved. Directed relationships, evidence weights,
reference-occurrence counts and optional historical co-change relationships are
published separately. Co-change is undirected evolutionary evidence, not a
semantic dependency. Reverse impact widens for header/configuration/namespace changes
or unknown paths. Cold-start review order is versioned, deterministic and
`NON_PROBABILISTIC`: it is not history, debt or calibrated failure probability.

Standalone uploads use the same inventory and optional syntax/checker evidence
but have no build or Sonar context. Their debt is `UNAVAILABLE` and their
forecast is ineligible. When Tree-sitter is absent, the bounded lexical
fallback records directives, includes, macros and line metrics while explicitly
withholding transitive and semantic completeness.

## Optional tools and licenses

Cppcheck is opt-in via an existing executable, exact operator version pin and
bounded file list. No installation is performed:

```bash
python3 -m prediction.forecasting_multilanguage cfamily-analyze \
  --inventory /outputs/inventory.json --build /evidence/build.json \
  --coverage /evidence/coverage.json --cppcheck-executable /tools/cppcheck \
  --cppcheck-version 'Cppcheck 2.13.0' --tool-root /sources/project \
  --tool-path src/main.cpp --output /outputs/checked.json
```

Limits: 256 regular local files, 20 MB total input, 20 seconds, 2 MB combined
captured output. Rule/severity/location/version and failures are retained.
Cppcheck is GPL-3.0-or-later: operators must review redistribution/use obligations.
Tree-sitter is syntax-only, never semantic resolution or header coverage.
Glean remains a separate proof-of-fit: before adopting it, demonstrate offline
indexing, exact revision/context binding and graph parity; no service is required.

## Cache gate

SQLite keys bind repository/revision/tree, source/scope, tools/rules,
commands/includes/macros/lookups. Entries initially abstain. A fresh result must
pass exact comparison via `record_fresh_parity()` before reuse; a false hit marks
FAIL and disables that entry. Uncertain context must abstain or widen. No
production cache reuse is enabled by this implementation. Resource/recall
benchmarks are `NOT_TESTED`, not assumed improvements.

## Capability and execution evidence

| Capability | Status | Evidence / limitation |
| --- | --- | --- |
| Inventory, compile DB, scope reconciliation | SUPPORTED | Synthetic software regressions only |
| Standalone upload and hash-bound preliminary artifact | SUPPORTED | 45 focused CFamily regressions; 3 opt-in genuine-tool checks |
| AutoConfig evidence validation | SUPPORTED | Synthetic config/result claims; no real AutoConfig run |
| CMake/Make/Meson/Bazel context | PARTIAL | Static lexical metadata, not build semantics |
| Graph/references/co-change/reverse impact/review order | PARTIAL | Directed normalized include evidence and reference counts; semantic symbol resolution remains unavailable |
| SQLite parity/false-hit gate | SUPPORTED | Synthetic exact-match/mismatch checks |
| Cppcheck genuine execution | SUPPORTED | Real Ubuntu Cppcheck 2.13.0 smoke on C and C++ compile database; GPL-3.0-or-later |
| Tree-sitter genuine execution | SUPPORTED | Real pinned wheels parsed C, C++ and context-selected header |
| Glean | BLOCKED | No proof-of-fit or installed tool/service |
| Recall, latency, CPU, RAM, size, avoided work | NOT_TESTED | No genuine workload benchmark |
| Sonar entitlement, builds/scans | NOT_TESTED | No licensed domain verified; no builds/scans executed |

Observed environment: Python 3.12.3, SQLite 3.45.1. Tree-sitter and Cppcheck
were verified in an operator-controlled temporary environment; they are not
mandatory project dependencies. Their findings remain source/analyzer evidence,
never Sonar remediation minutes. Reproduce synthetic proof with
`python3 -m pytest -q tests/test_cfamily_analysis.py`.

The opt-in genuine-tool checks are in `tests/test_cfamily_real_tools.py` and
use `CFAMILY_CPPCHECK_EXECUTABLE` plus `CFAMILY_CPPCHECK_VERSION`; they never
install tools. Native SonarQube execution is `BLOCKED_LICENSE`: no entitled
server, CFamily plugin/license evidence, scanner submission, or Build Wrapper
was configured. Sonar native measurements therefore remain unavailable rather
than zero or estimated.
