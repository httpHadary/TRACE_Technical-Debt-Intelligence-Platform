# Risk feature source/provenance map

## Upstream File Risk Explorer

- Repository: `https://github.com/FadyYosry77/TechDebt360-MVP`
- Recovered branch: `feature/file-risk-explorer`
- Full revision: `8806bfd35072c554d4e9b9a49ef40b46c00f1977`
- Its tree matched main `77d3e877439a02a0a1b1fbf886bbb2b62fe93e45` at inspection.
- TRACE base: `842cb94138885050db08dc04c083104f26fcd29c` (dev at preparation).

| Existing source | Port destination | Deliberate differences |
| --- | --- | --- |
| `forecasting_mvp/file_risk.py` | `ai-service/app/file_risk/core.py`, `tesoro.py` | Selected revision/cutoff anchoring, missing shallow/empty history, repository/revision Sonar checks, exclude foreign paths/symlinks, offline safetensors-only neural loader, stronger integrity checks |
| `forecasting_mvp/api.py` risk routes only | `ai-service/app/file_risk/api.py` | Standalone risk-only server; no persistence/CFamily replacement; missing numeric values sort last |
| `forecasting_mvp/cli.py` risk commands | `ai-service/app/file_risk/__main__.py` | Dedicated `build`, `verify`, `serve`; explicit local model path |
| `forecasting_mvp/static/file-risk.html`, `file-risk.js`, `style.css` | `ai-service/app/file_risk/static/` | Original assets retained in separate package |
| `examples/file_risk/run_demo.py` | `ai-service/app/file_risk/demo.py` | Relocated imports; synthetic Sonar rows now bind repo/revision |
| `tests/test_file_risk.py` (five tests) | `ai-service/tests/file_risk/test_file_risk.py` | Relocated imports/resources; fixtures include binding proof; extra API failures |
| `FILE_RISK_EXPLORER.md` | `documentations/ai-service/FILE_RISK_EXPLORER.md` | Updated contracts/setup/API and temporal safety notes |
| `TESORO_INFERENCE_EVALUATION.md`, `TESORO_INFERENCE_VERIFICATION.md` | Same names under `documentations/ai-service/` | Preserve historical negative findings, distinguish upstream execution from this port |

Original `review-priority-v1` threshold/explanation logic is unchanged. The
upstream core is standard library; Java parser and neural runtime are optional.
The existing Java source-span helper is retained, not represented as a new
validated extractor. Model warnings remain separate from policy.

## Local SATD RemovalModel source

Local source (read as text only):
`TechDebt360-MVP/kaggle_auxiliary/td360_aux/models.py:37-83`.

- Full `models.py` SHA-256:
  `36a4aa3040be1e0045bdbf39587b5a3f1ad68c4b9a46ae74e221039dc45c591b`
- Full `contracts.py` SHA-256:
  `230777a57327538c943fe8c7e036dfd064220169276a4b1f713ee5fd5965e8ed`
- Port: `ai-service/app/satd_removal/model.py` retains `vectorizer` and
  `RemovalModel.fit/predict/baseline`; effort-model code is deliberately excluded.
- `contracts.py` retains `TextRequest`, normalized-text/group helpers and only
  the comment-removal branch of the auxiliary output contract.
- `__init__.py` adds an explicit injection/batch validation boundary, does not
  change fit math, and records source hashes in output provenance.

Hashes identify inspected source, not a fitted deployment artifact. No real-data
SATD checkpoint has been admitted. Fictional smoke artifacts were not inspected,
loaded, copied or distributed. No source licensing permission is inferred from
this attribution; parent/team must retain applicable repository notices and
resolve any publication permissions.

## Forecast reuse and PR boundary

`ai-service/app/risk/legacy_forecast.py` invokes the existing dev
`app/prediction-models/prediction/forecasting_mvp/persistence_flow.py:derive` in a
process-local legacy import environment. No forecasting source is copied or
modified. CFamily measurement snapshots are not described as trained risk.
No changes to #301, its branch, existing routes or operator environments are
needed. New entry points under `app/{file_risk,satd_removal,risk}` and tests under
`tests/{file_risk,satd_removal,risk}` can be called by #301 after merge.
