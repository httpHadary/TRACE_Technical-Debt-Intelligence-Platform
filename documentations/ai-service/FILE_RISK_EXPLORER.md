# File Risk Explorer

This is an additive, local, read-only evidence workflow, ported from the
existing File Risk Explorer. It is **not a trained risk prediction model**.
It does not scan SonarQube, read application databases, train a model, distribute
project debt to files, or blend neural scores into measured debt or priority.
The four-capability integration is described in [RISK_ENTRYPOINTS.md](RISK_ENTRYPOINTS.md).
Source mapping and change boundaries are in [RISK_SOURCE_MAPPING.md](RISK_SOURCE_MAPPING.md).

## Setup and synthetic demo

The core, CLI, server and handoff require only Python 3.10+ and Git. Run from
`ai-service/` so `app` resolves without changing installed application packages:

```bash
python -m app.file_risk.demo
```

This prints a temporary registry directory. It creates three fictional Java,
Python and TypeScript files in a local Git repo, and synthetic Sonar-shaped
rows explicitly marked `SYNTHETIC_NOT_SONAR_SCAN`. The expected priorities are
High (240 minutes), Medium (85 minutes), Low (observed zero). There is no trained
model, Sonar scan, remote clone, operator-data collection or accuracy evidence.

```bash
python -m app.file_risk serve --registry /printed/registry --port 8765
```

Open `http://127.0.0.1:8765/file-risk`. This is a separate server, so use a
different port when legacy persistence/CFamily presentation is already running.
It does not replace those routes or their static assets.

## Build and verify a bundle

Use an operator-authorized existing local repository and full selected commit:

```bash
python -m app.file_risk build \
  --repo /path/to/repository --revision FULL_LOWERCASE_COMMIT_HASH \
  --sonar-measures /path/to/measures.json \
  --sonar-issues /path/to/issues.json --out /path/to/registry/new-bundle
python -m app.file_risk verify /path/to/registry/new-bundle
```

The optional Sonar arguments may be omitted; missing observations stay missing.
`out` must not exist. The new directory has exactly `manifest.json`,
`files.json`, and `source.json`. Atomic publication follows verification.
Canonical JSON SHA-256 identities bind files, source and manifest metadata.
These hashes detect corruption, **not** an untrusted operator's forged claims;
there is no digital signature or independent Sonar admission in this feature.

### Measures contract

JSON is a list or `{"measures": [...]}`; CSV is also accepted. One row per
normalized repository-relative file path, with `file_path` (`path` or
`component` aliases accepted), `repository_id` equal to the local repo basename,
and `source_revision` (`revision` alias) equal to the full selected commit:

```json
{
  "measures": [{
    "file_path": "src/PaymentService.java",
    "repository_id": "my-repository",
    "source_revision": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "language": "Java",
    "sqale_index": 120,
    "analysis_id": "operator-export-analysis-id",
    "analyzer_domain": "operator-described-analyzer-version-and-rules",
    "measurement_provenance": "operator-provided export; permission retained locally"
  }]
}
```

`sqale_index` (preferred if both supplied) or
`maintainability_debt_minutes` carries nonnegative finite analyzer minutes.
Additional nonmetadata columns are preserved as numeric metric observations.
Empty, invalid, negative or nonfinite measures are `MISSING`, never coerced to
observed zero. Zero is `OBSERVED`. Metadata is not treated as a metric.
Duplicate paths, traversal, absolute paths and non-list tables are invalid.

Missing or mismatched revision/repository proof rejects the row's measures:
their values become null and source status becomes `REJECTED`, with the reason
and original source metadata retained. Files absent from the selected tree
are not invented; paths are recorded in `source.rejected_paths`. Supported
source files are Java, Python, JS/JSX and TS/TSX; symlinks/submodules are excluded.

### Issue contract

JSON list or `{"issues": [...]}`. Each issue needs the same path,
`repository_id`, and `source_revision` binding. Optional fields include `rule`,
`severity`, `type`, `message`, `line`, `effort` (e.g. `1h30min`) or
`effortMinutes`. Issues are annotations, not summed into measured minutes or
used by the original priority thresholds. Unbound issue content is excluded
from `issues`; reason/provenance is retained in `rejected_issues`.

### Git temporal contract

The selected commit, not HEAD or current branch, defines the source tree,
ancestor history and cutoff (selected committer timestamp). A commit is included
only if reachable from that commit and its timestamp is no later than cutoff.
30/90-day windows are inclusive. Backdated descendants and other branches never
enter the evidence; future-dated ancestors are excluded. Rename tracking remains
`PATH_ONLY_NOT_FOLLOWED`; no rename inference is added. A complete history can
legitimately observe zero recent commits. Empty path history and shallow clones
are `MISSING`, not observed zeros. This is committer-time evidence, not proof of
real-world work dates. Git execution is read-only and has a 120-second timeout.

## Priority policy (unchanged upstream `review-priority-v1`)

| Level | Evidence condition |
| --- | --- |
| High | Debt >=120, **or** debt >=30 and >=10 changes/90d, **or** churn >=1000 and >=15 changes/90d |
| Medium | Otherwise debt >=30, **or** >=5 changes/90d, **or** churn >=200 |
| Low | Otherwise at least one observed debt/activity source |
| Unknown | Neither verified debt nor observed Git activity |

Churn is added plus removed lines in 90 days. This is evidence-based review
priority, not failure probability, repayment effort, or validated predictive
accuracy. AI warnings do not change thresholds or priority explanations.

## Read-only API

Prefix: `/api/mvp/v1/file-risk`.

| GET | Result |
| --- | --- |
| `/bundles` | Complete verified manifests |
| `/bundles/{bundle_id}` | One manifest |
| `/bundles/{bundle_id}/files` | File evidence records |
| `/bundles/{bundle_id}/files/{file_id}` | One record and all separate evidence sections |

List filters: `repository`, `language`, `priority` (case-insensitive exact match).
Sorting: `sort=path|debt|activity`, `order=asc|desc`; missing numeric evidence stays
last in both directions. Unknown or duplicate query parameters are invalid.
Every request re-verifies artifacts; corrupt bundles return 409, unknown
identities/routes 404, malformed queries 422. Nonlocal Host headers return 403;
mutation methods return 405. Binding is restricted to `127.0.0.1`. The UI uses
text nodes (not evidence-derived HTML), a self-only CSP and `no-store` responses.
It is a trusted-local operator tool, not an authenticated public multiuser API.

Each file result has `file_id`, `repository_id`, `revision`, `path`, `language`,
separate `sonar`, `git`, `ai`, `priority`, and `evidence` sections. The debt
observation is `{value, status, reason}`; provenance and selected cutoff are
retained. No single numerical "risk score" is returned.

## Optional experimental Tesoro

Install optional parser/AI requirements in a separate approved environment only:

```bash
python -m pip install -r requirements-file-risk-parser.txt
python -m pip install -r requirements-file-risk-ai.txt
```

This does not authorize acquisition, training, redistribution or use of weights.
The operator must separately authorize and stage a **real local directory** with
config/tokenizer files and safetensors weights, retaining pinned checkpoint
provenance. No assets ship here. Do not place pickle/`.bin`/`.pt`/`.pth` files
or symlinks in the directory. Add:

```text
--experimental-ai --model-id NamCyan/codebert-base-technical-debt-code-tesoro
--model-revision 849dd197ba21ba88651d400af95103c5bc30e21e
--local-model-path /approved/local/snapshot --max-methods 20
```

The adapter forces `local_files_only=True`, `trust_remote_code=False` and
`use_safetensors=True`. Only the two upstream CodeBERT/GraphCodeBERT model IDs
are accepted. Revision must be pinned (40 lowercase hex); it is an operator
claim, not independent proof that the local files originated at that revision.
Local asset hashes are retained; no full local asset path is published.
Missing assets/runtime/parser produce `BLOCKED`; unsupported languages produce
`UNSUPPORTED`; disabled inference is `NOT_RUN`.

Requests are bounded to 1–2000 methods per file (default 200), token length
1–512 (default 512), 2 MiB Java source per file and 256 KiB per method. Method
overflow is explicit in failures; method failures never alter priority. Parsing
uses the upstream javalang AST and its original brace-based source-span helper;
the latter is approximate for complex Java syntax/comments. No service-level
wall-clock/memory sandbox is claimed for optional neural execution: use an
operator-limited process for untrusted workloads.

The sigmoid label order is `DESIGN, IMPLEMENTATION, DEFECT, TEST`, based on
Tesoro repository provenance, not generic checkpoint label names. Scores are
warnings, **not calibrated probabilities**, verified defects or analyzer minutes.
Checkpoint licensing remains unresolved. The upstream negative synthetic
evaluation is preserved in [TESORO_INFERENCE_EVALUATION.md](TESORO_INFERENCE_EVALUATION.md);
historical runtime evidence is in [TESORO_INFERENCE_VERIFICATION.md](TESORO_INFERENCE_VERIFICATION.md).
Neither establishes validation or runtime execution in this port.

## Verification

From `ai-service/`:

```bash
python -m pytest -q tests/file_risk tests/satd_removal tests/risk
python -m compileall -q app/file_risk app/satd_removal app/risk
```

The SATD tiny-fit test additionally requires optional numpy/scikit-learn.
Tests use local Git, fictional measures and mocked neural boundaries; they
prove software contracts, not predictive validity. See the implementation
handoff for the exact interpreters, commands and compatibility results used.
