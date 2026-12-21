# Verification

Use Python 3.12 and keep optional neural/research environments separate. Do not
install into an operator environment just to turn an environmental blocker green.
No model training/download/inference or production scan is part of these checks.

From the repository root:

```bash
python3 -m pytest ai-service/tests/preprocessing ai-service/tests/satd ai-service/tests/orchestration ai-service/tests/benchmarks -q
python3 -m pytest ai-service/tests/prediction/test_persistence_flow.py ai-service/tests/prediction/test_persistence_api.py ai-service/tests/prediction/test_native_project_persistence.py -q
python3 -m pytest ai-service/tests --collect-only -q
python3 -m pytest ai-service/tests -q
python3 ai-service/main.py documentations/ai-service/request.example.json
python3 -m compileall -q ai-service/app ai-service/main.py ai-service/tests
git diff --check
```

Service-level `pytest.ini` discovers `tests/`; repository-root invocation should
name `ai-service/tests`. A root-wide scan also sees unrelated services and is not
the AI service test gate. All migrated tests remain discoverable; absent optional
dependencies are reported as collection failures, not hidden by automatic skips.

## Baseline and honest limitations

Baseline `842cb94138885050db08dc04c083104f26fcd29c` was checked with the supplied
operator interpreter before migration. Full collection failed for absent
`networkx` and `torch` (three test modules). Excluding those three modules only,
the completed baseline had **2260 passed, 15 failed, 3 skipped, 3 setup errors**.
Failures include missing optional sklearn, existing archived document/fixture
paths, unavailable native sandbox/runtime expectations and runtime integrity
checks. These are not scientific model accuracy results. The final handoff must
separately report the equivalent migrated suite and focused new checks; do not
describe the full suite as passing while these blockers remain.

## Consolidation results (2026-12-13)

Using `/home/hp/tst/td360_v3_real_operator_v0100/.venv/bin/python` without
modifying that environment:

- Focused new/component suites plus persistence flow/API/native project suites:
  **206 passed** in 39.42 seconds.
- Equivalent broad suite, explicitly excluding only the same three modules
  blocked at baseline collection: **2336 passed, 13 failed, 3 skipped, 3 setup
  errors** in 192.17 seconds. All remaining failing/error test identities were
  also failing/error at baseline; no newly failing identity remained.
- Full collection still reports the same three absent-dependency modules:
  `test_forecasting.py` (`networkx`), `test_phase6_1b_native_contracts.py` and
  `test_phase6_1c_assignment.py` (`torch`). Excluding those modules, service-root
  default discovery collects **2355 tests**; no original Python test file is lost.
- Six documented research-router unittest checks pass with injected mocks.
- Executable JSON example, new Markdown relative links, strict new JSON parsing,
  Python compilation, and `git diff --check` pass.
- Imported aggregate JSON is byte-identical to #297. The merged SATD README is
  unchanged. Changed text was checked for common credential patterns and binary
  additions; none found. This is a scoped check, not a comprehensive security audit.

Remaining broad failures: missing matplotlib package metadata (two), missing
archived scanner log (one), pinned NumPy/runtime integrity requirements (three),
and archived research/rights document references (seven failures plus three
setup errors). Historical documents/evidence were not rewritten to conceal them.

Offline focused coverage includes real local Git snapshots, explicit predictor
stubs, one-load batch reuse, canonical evidence, missing neural assets, failures,
profile validation, alias conflicts, nonfinite/negative rejection, label exclusion,
missing latest stock, incompatible domains, deterministic hashes/order, read-only
inputs, launcher/module imports without optional dependencies and native debt
accounting. Benchmark checks use injected mocks, never native model execution.

## Final publication check (2026-12-13)

After the integration review fixes, the combined component and persistence
command below passed **286 tests and 42 subtests** in 30.42 seconds with the
same operator interpreter:

```bash
python3 -m pytest ai-service/tests/preprocessing ai-service/tests/satd ai-service/tests/orchestration ai-service/tests/benchmarks ai-service/tests/prediction/test_persistence_flow.py ai-service/tests/prediction/test_persistence_api.py ai-service/tests/prediction/test_native_project_persistence.py -q
```

The documented JSON launcher example, Python compilation, and staged/unstaged
whitespace checks also passed. The example intentionally returns `PARTIAL`:
it preserves missing columns, supplies rule-based SATD evidence and persistence
forecasts, and reports absent architecture/risk models rather than fabricating
their outputs. Review regressions cover future remediation-target leakage,
rule evidence surviving neural abstention, and nonfinite research-router inputs
and predictions. The broad suite was not rerun after these narrow fixes; its
previously measured baseline limitations above remain applicable.
