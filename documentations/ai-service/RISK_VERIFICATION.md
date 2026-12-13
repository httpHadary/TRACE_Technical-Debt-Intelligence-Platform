# Risk-component verification

## Scope

This verifies the port of the existing File Risk Explorer and SATD removal
algorithm, their explicit-input handoff, and preservation of current persistence
and CFamily behavior. It is software verification, not predictive validation.
No real model weights were downloaded, loaded, serialized or published. No
production Sonar scan or operator-data collection was performed.

## Final checks (2026-12-13)

Run component checks from `ai-service/`:

```bash
python -m pytest tests/file_risk tests/satd_removal tests/risk -q
python -m compileall -q app/file_risk app/satd_removal app/risk tests/file_risk tests/satd_removal tests/risk
node --check app/file_risk/static/file-risk.js
python -m app.file_risk.demo
```

- **44 passed** in the separate `/tmp/opencode/trace-risk-tests` environment,
  with optional NumPy/scikit-learn installed there only. One external pytest
  plugin deprecation warning was reported. The original algorithm's only fit
  is a tiny fictional in-memory engineering fixture, never a released model.
- Dashboard tests execute Node with a minimal DOM/fetch harness; they verify
  selection/detail/filter reset and stale-response handling, not browser layout.
- Real local Git tests cover selected ancestry, upper/lower timestamp bounds,
  shallow/empty history, non-UTF8 source, and missing/mismatched Sonar binding.
- Read-only API tests cover filters, details, mutations, Host restrictions,
  corruption including non-object manifests, and preserved priority rules.
- Mocked neural tests cover offline safetensors admission, absent dependencies,
  pin requirements, bounded methods and independent warning/priority outputs.

Using the supplied operator interpreter, from
`ai-service/app/prediction-models/`:

```bash
python -m pytest tests/test_persistence_flow.py tests/test_persistence_api.py tests/test_native_project_persistence.py tests/test_cfamily_api.py tests/test_cfamily_native.py -q
```

**148 passed**. This legacy suite requires that working directory for its
subprocess imports; invoking it from the repository root initially produced one
`ModuleNotFoundError: prediction`. Re-running from its documented source root
passed without modifying legacy code or the operator environment.

A temporary combined tree of PR301 commit
`3b2ad49217d01a977d21248d44598467bfd0f427` plus these additive risk files passed
**197 tests and 42 subtests**, with **1 deselected** (the optional tiny fit) using
the operator interpreter. This covered preprocessing, SATD, orchestration,
benchmarks and the risk components together, including moved fixture paths.
The tiny fit passed in the separate environment above. No existing #301 path is
modified; the risk-only index is `RISK_README.md`, avoiding its README add/add
conflict. Compilation, JavaScript syntax and whitespace checks also passed.

## Remaining boundaries

- No admitted real-data SATD-removal checkpoint ships; callers must inject a
  trusted fitted model with explicit provenance. Absent models are NOT_CONFIGURED.
- Tesoro remains disabled by default, Java-only, local-only and experimental.
  Checkpoint licensing and semantic mapping remain unresolved; the preserved
  negative synthetic evaluation does not establish calibrated prediction.
- Source hashes and operator revision claims are provenance, not signatures or
  independent authenticity/deployment admission.
- Optional neural execution has input limits but no hard memory/wall-clock
  sandbox; Java source spans retain upstream parser/helper limitations.
- No actual neural inference, browser automation or complete historical research
  suite was run. PR301's separately documented broad-suite blockers are not
  resolved or concealed by these focused checks.
