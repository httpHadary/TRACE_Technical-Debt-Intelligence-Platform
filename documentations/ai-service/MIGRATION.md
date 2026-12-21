# Layout and provenance

Application components live under `ai-service/app/`; tests live under
`ai-service/tests/{prediction,satd,preprocessing,orchestration,benchmarks}`.
The thin JSON launcher, pytest configuration and requirements live at service
root. New detailed documentation is centralized here. Existing historical docs
and evidence remain in place, with corrected links from newly imported guides.

`app/prediction-models` retains its source/examples/tools layout because the
existing prediction CLIs and evidence code use sibling imports. New
`app.prediction` extends the package search path through a small documented
compatibility boundary; old `PYTHONPATH=ai-service/app/prediction-models` imports
remain valid. Requirements moved to service root; `requirements-prediction.txt`
is the former prediction requirements, and dev/forecast/Chronos lock files retain
their contents except the dev include's renamed target. Source hashing reads
the new requirement locations, not stale legacy paths.

All original prediction test files were relocated, not discarded. Fixture roots
now point explicitly to the unchanged source examples/tools. Shared offline Git
and fake analyzer fixtures live in `tests/conftest.py`. The three old orchestration
test files were empty and remain; real tests now exercise the explicit runner.
The old three-positional-ID runner and unfinished LangGraph model nodes were not
functional; use the [versioned explicit-input contract](MVP.md). The invoke facade
remains available, but does not query a DB or fabricate a model output.

## Consolidated source PR mapping

| Closed source | Included work | Pinned source |
|---|---|---|
| #294 | Newer canonical SATD is already merged through #300; preserved, with lazy imports only | baseline dev `842cb94138885050db08dc04c083104f26fcd29c` |
| #296 | Java Tree-sitter snapshot service/schema, weekly/module integration and regression tests; canonical CodeBERT adapter added | `57df4340d10f1ef549e5754663073e640ed9e057` |
| #297 | Aggregate-only benchmark artifacts, research router, six routing tests and caveated reports | `be29c0641417b5356c08f333e6b56539bbf28e43` |
| #289 | Only five Chronos handoff/model/results guides, relocated and relinked | `4535e9b41bc21e46c3bfc05ece582bd110841549` |

The three imported commits above were authored by **Fady Youssery**. Their
contributions/provenance are retained; this consolidation does not claim new
experimental results. It does not import #289's unrelated branch history or
replace #300's SATD README. No raw/private data, models, credentials or new binary
assets are added. Parent publication should retain source attribution in the PR
and consolidated commit, refresh dev, and open exactly one PR without auto-merge.
