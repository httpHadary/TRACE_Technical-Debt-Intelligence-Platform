# SATD candidate evidence service

This standalone service creates revision-bound Java comment evidence for the
weekly module technical-debt pipeline. Pinned Tree-sitter Java parsing returns
every comment in eligible source files; the SATD classifier labels each comment
`SATD`, `NOT_SATD`, or `ABSTAINED`. Rule matches are `CANDIDATE` evidence, not
ground truth, calibrated probabilities, debt minutes, or proof of remediation.
The service does not scan a live repository or download/train a model.

## Standalone invocation

From the repository root, provide the exact full commit, frozen module mapping,
UTC snapshot boundary, and output path. An existing output is never overwritten.

```bash
python3 ai-service/app/satd/satd_service.py \
  --repo /path/to/local/repository \
  --commit FULL_GIT_OBJECT_ID \
  --repository-id example-repo \
  --module-strategy /path/to/workspace/module_strategy.json \
  --snapshot-time-utc 2026-12-05T00:00:00Z \
  --output /path/to/new/satd-snapshot.json
```

The weekly module builder invokes the service itself, after the existing
snapshot verifier has proved the exact eligible-file inventory and source
hashes. SATD source scope and module mapping reuse `modules.py`; no separate
production-scope policy is introduced.

## Schema and outputs

The versioned [JSON Schema](snapshot.schema.json) defines `satd-snapshot-v1`.
Each JSON record binds repository ID, full commit, Git tree,
UTC snapshot time, eligible files, file/blob/source hashes, module IDs, line
ranges, comment hashes/text, detector/parser versions, classifier labels, candidate rules, statuses, and a
content SHA-256 plus deterministic snapshot ID. Execution time, extractor/code
version and retrospective source provenance are recorded separately; historical
online availability is explicitly not claimed. Comment text/hashes normalize
CRLF/CR to LF while file hashes retain the exact Git bytes. Tree-sitter returns every
`line_comment` and `block_comment` node. Candidate rules currently
recognize TODO, FIXME, XXX, HACK, WORKAROUND, TEMP/TEMPORARY, technical-debt
language, and not-implemented comments. Strings, character literals, and Java
text blocks are excluded by the grammar. A parser error marks the affected file
`UNAVAILABLE` rather than risking a false empty scan.

`OBSERVED` means comment extraction completed for that file/module; a complete
scan with no matching comments has a candidate count of zero. `UNAVAILABLE`
means a file could not be fully decoded/lexed, and the affected module count is
null, not zero. The snapshot retains extraction failure codes and does not
present partial module counts as complete. Whole-snapshot status is
`UNAVAILABLE` if any file fails; unaffected modules can remain `OBSERVED`.

Weekly outputs are in the module generation and its mirrored workspace:

| Artifact | Purpose |
|---|---|
| `satd_snapshots.jsonl` | Full immutable revision-bound SATD evidence, one snapshot per observed week |
| `satd_snapshot_manifest.json` | Snapshot IDs, exact revisions/times/statuses and snapshot artifact hash |
| `satd_analyzer_links.jsonl` | Same-file/module SATD/analyzer evidence links for review only |
| `module_weekly_state.csv` | Separate `satd_*_t0` module features and status |
| `module_latest_snapshot.csv` | Latest module features including separate SATD fields |
| `module_td_mart.csv` | Past-only SATD features joined at exact origin module/revision; TD/SQALE targets unchanged |

Module features include SATD status, all-comment count, SATD/NOT_SATD counts,
rule-candidate and candidate-file counts,
review-link count, detector version, and exact snapshot ID/hash. Analyzer overlap
is a `REVIEW_LINK_ONLY` relation: it never changes analyzer issue counts or
effort arithmetic. SATD remains outside TD principal and SQALE. The same
snapshot's comment disappearance at a later revision is not repayment or
closure evidence.

All generation files are checksummed in `module_generation.json` and checked by
the multi-repository generation verifier. Consumers must require a `COMPLETE`
generation and verify its hashes. Chronos/forecasting is not activated here;
the columns only prepare a separate future covariate path. No model checkpoint,
training, or calibration is included.

## Model adapter

An optional adapter can be passed to the standalone CLI as `--adapter
module:factory`. It must implement `annotate(comment) -> bool | None`; `true`
marks SATD, `false` marks NOT_SATD, and `None` marks ABSTAINED. Numeric scores
are rejected, adapter
results are not used in rule-derived feature counts, and no adapter/checkpoint
is bundled or approved by default. Adapter version is recorded in evidence.
