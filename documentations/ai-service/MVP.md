# Offline MVP quick start

From the repository root (Python 3.12):

```bash
python3 ai-service/main.py documentations/ai-service/request.example.json
```

This synthetic request executes without neural dependencies or network access.
It intentionally has incomplete optional feature columns; missing is not zero.
The three persistence forecasts are available at 3/4/12 measured revisions,
not days. The explicit rule detector returns candidate evidence, not CodeBERT
inference. An incomplete feature vector never enters a model; persistence reads
only its separately validated observations.

Callable usage (from `ai-service/`, or with `PYTHONPATH=ai-service`):

```python
import json
from app.orchestration.orchestrator.runner import run_analysis

with open('../documentations/ai-service/request.example.json') as source:
    request = json.load(source)
result = run_analysis(request)
print(json.dumps(result, allow_nan=False))
```

## Request v1

`version`, `analysis_id`, `repository_id`, full lowercase `commit_sha`, and
`columns` are required. Optional keys are `profile`, `observations`, `satd`, and
`architecture`; unknown top-level keys are rejected. The request must be JSON
compatible; NaN/infinities are not JSON measurements. A Python `prepare` caller
can obtain per-column invalid-value diagnostics before request serialization.

- `columns`: analyzer/activity measurements only. See [profiles](PREPROCESSING.md).
- `observations`: an already-collected persistence source object. The adapter
  validates it with the existing persistence contracts, then requires the same
  repository and latest revision as this request. It never scans or fills stock.
- `satd`: `detector` is `rules` or `codebert` (default). Provide a `comments` array
  of objects with `text` and optional `file_path`, `language`, `line_start`,
  `line_end`, `module_id`. Reference labels are never passed to a predictor.
  Alternatively provide `snapshot` as described in [SATD](SATD.md). Never both.
  `model_path` is an explicit local directory; omitted assets yield
  `NOT_CONFIGURED`. Python callers may inject `satd_predictor=loaded_predictor`,
  which exposes `classify(text)` and is reused across all comments. Optional
  `model_version` records the operator's local model version; unknown versions
  stay null, not an invented checkpoint identity. Source is local or `INJECTED`.
- `architecture`: separate JSON measurement object, echoed without any numeric
  effort multiplier. It is not a forecast input or a validated architecture score.

Inputs and local Git working trees are not modified. Invalid top-level
contracts raise `ValueError` (CLI exit 2 and a JSON stderr diagnostic). Independent
component failures return typed stage errors, retaining other evidence.

## Result v1

The result retains analysis/repository/revision identity and includes `features`,
`satd`, `forecast`, `architecture`, `summary`, and `errors`. Each capability has
its own status; top-level `PARTIAL` is not a success claim for missing stages.
`AVAILABLE`, `INCOMPLETE`, `INVALID`, `UNAVAILABLE`, `NOT_CONFIGURED`,
`NOT_REQUESTED`, and `PARTIAL` distinguish usable, missing, rejected, failed,
unconfigured, unrequested, and mixed work. Forecast rows retain their original
availability reasons. `summary.risk_score` is null and no trained remediation
prediction is claimed. Static analyzer minutes, SATD evidence and architecture
remain separate.
