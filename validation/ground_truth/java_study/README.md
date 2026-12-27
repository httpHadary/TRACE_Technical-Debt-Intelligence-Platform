# Reproduce the Java evidence study

[Release decision](REPORT.md) · [Project ledger](RESULTS.md) · [Pre-evaluation protocol](PROTOCOL.md) · [Raw receipts](evidence/)

Run from TRACE's repository root with the local ground-truth framework and its Java analysis components present. The modules are opt-in. No services, database credentials, training jobs, repository builds or changes to application defaults are required. Use a dedicated environment, CPython 3.12 on Linux, Git with first-parent merge diffs, a full JDK 17 (including `jdeps` and `javac`) and UTF-8. The measurements used OpenJDK 17.0.21.1. Compiler diagnostics, package versions and CPU arithmetic can affect exact hashes.

## Quick check and review

```bash
python3.12 -m venv /tmp/trace-review
source /tmp/trace-review/bin/activate
python -m pip install -r validation/ground_truth/java_study/requirements.txt
export PYTHONPATH=ai-service:ai-service/app/prediction-models OPENBLAS_NUM_THREADS=1
python -m validation.ground_truth.java_study.verify
python -m unittest validation.ground_truth.java_study.test_java_study
python -m validation.ground_truth.java_study.tables > /tmp/trace-results.md
diff -u validation/ground_truth/java_study/RESULTS.md /tmp/trace-results.md
```

To review Java sources in place, substitute real paths and one-based lines relative to a trusted, fixed checkout. For a narrow production-only review, choose the source root accordingly. The command scans regular Java files recursively and omits symlinks. No source is sent to a model.

```bash
python -m app.file_risk.java_inspect /path/to/project src/main/java/demo/Store.java:83 src/main/java/demo/Store.java:120 --compiler
python -m app.file_risk.java_review /path/to/project --limit 20
python -m app.file_risk.java_migrations /path/to/project
```

`java_inspect` writes one JSON object per query. It uses the same snapshot for all locations. Peers are restricted to the cursor. The marker list, incoming and outgoing direct calls and API findings describe the file. Coverage describes the tree. A peer group is one comparison, and its extra witnesses may be unrelated. Multiple overlapping comment hypotheses can concern the same admission. Do not total these lists as debts. The compiler is optional. It runs with an empty project classpath, no annotation processing, 1 GiB heap limit and 180 s timeout per pass. Only use isolated resources for unknown repositories. The standalone review prints the global queue. The migration command prints declaration-level deprecation advice, without making edits.

For repeated queries from Python, use `ReviewSession.open(Path(root), compiler=True)` and `session.query(path, line)` from `app.file_risk.java_inspect`. Rebuild after changing files. Treat returned records as read-only. `app.file_risk.java_history.ChangeIndex` supports `observe(added_or_modified, removed)` in chronological order. Call `rank(current_files, "joint_directory", seed)` before observing a change. Its output is an ordered list of co-edit candidates. The seed must be a known modified file. The study does not supply an independently defensible urgency threshold.

### Try the H2 transaction case

This extracts only the pinned Java production sources into a new scratch directory. No project build is required.

```bash
demo=$(mktemp -d)
python - "$demo" <<'PY'
import sys
from pathlib import Path
from validation.ground_truth.java_study.repairs import HERE, documents, read
case = next(c for c in read(HERE / "repairs.json") if c["project"] == "h2database/h2database")
for path, body in documents(case, "before", Path("/tmp/trace-java-cache/archives")).items():
    target = Path(sys.argv[1]) / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)
PY
python -m app.file_risk.java_inspect "$demo" h2/src/main/org/h2/engine/SessionLocal.java:661 h2/src/main/org/h2/engine/SessionLocal.java:798
```

Both queries should reach the same group containing the reset operations in `commit` and `rollback`. The third peer is `rollbackToSavepoint`. Review the [actual maintainer change](https://github.com/h2database/h2database/commit/3f2e1e8223a443c17bad2d364887c1324da0924d) to see the consolidation. The supplied line is essential to the cursor comparison.

## Rebuild external results

The command below fetches public data and writes to a **new** directory. Keep the cache outside the repository. Each task may also run separately with another new output directory. Allow several minutes and multiple GiB of free space for Git history, snapshots and compiler working files. The source panels scan Java files only. Git repositories are cloned without checkout. No application under evaluation is launched.

```bash
python -m validation.ground_truth.java_study.replay /tmp/trace-java-cache /tmp/trace-java-results source history satd ownership calibration
python -m validation.ground_truth.java_study.verify --compare /tmp/trace-java-results
```

* `source` acquires both snapshots for all three manifests, reruns all rankings and API cases, checks attribution against classfiles, and repeats the exposure, boundary and indexed-query audits. Development and validation are grouped in the API and history receipts ending in `-validation`. Check the partition on each record.
* `history` needs the full ancestry of each preimage in the repair panel, including old first-parent commits. `calibration` acquires the four additional histories, frozen compiler inputs and the pinned upstream calculation module, which is hash-checked before import. It invokes pure calibration functions only. If upstream access requires a local checkout, place the exact file from `d39cbc5b` in the cache root as `adjusted_remediation_effort.py`.
* `satd` fetches [MAT](https://github.com/Naplues/MAT/tree/42481f055c442df1d2bb8f4a3991ff0c9fc31c08/dataset) and the [SATDBailiff workbook](https://github.com/bbchristians/SATDBailiff-site/blob/8f2cbc6fef31e3286e0971e821e81d0db9f4da08/data/sample-validation.xlsx), plus mapped Java snapshots. `ownership` uses the pre-existing [MLCQ selection](../transfer/evidence/smells.json) and checks reconstructed source hashes. The [original ratings](https://zenodo.org/records/3666840) and [selection code](../transfer/smells.py) support independent review.
* A network error, lost Git revision, altered source or changed output is a reproduction failure. Inspect the reported file. Remove only the affected download from the dedicated cache when retrying a corrupted transfer. Do not silently drop cases or overwrite archived results.

## CPU forecast replay

Use a separate environment. The release database is about 1.54 GB. The script checks its full SHA-256 and the model artifacts. Use real files in the checkpoint directory. The experiment reads the database in read-only mode.

```bash
cache=/tmp/trace-java-cache
mkdir -p "$cache/model" /tmp/trace-java-forecast
curl -fLsS --retry 3 https://github.com/clowee/The-Technical-Debt-Dataset/releases/download/2.0.1/td_V2.db -o "$cache/td_V2.db"
for artifact in README.md config.json model.safetensors
do
  curl -fLsS --retry 3 "https://huggingface.co/autogluon/chronos-2-small/resolve/ddec01313e50b6bc58ebaa92ede81bc24a3d9f9a/$artifact" -o "$cache/model/$artifact"
done
python3.12 -m venv /tmp/trace-forecast-env
fc=/tmp/trace-forecast-env/bin/python
"$fc" -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.11.0+cpu'
"$fc" -m pip install chronos-forecasting==2.3.2 transformers==4.57.6 numpy==2.5.5 pandas==3.0.2
PYTHONPATH=ai-service/app/prediction-models "$fc" -m validation.ground_truth.java_study.forecast "$cache/td_V2.db" "$cache/model" /tmp/trace-java-forecast/forecast.json.gz
python -m validation.ground_truth.java_study.verify --compare /tmp/trace-java-forecast
```

## Regression policy

The manual `replay` input in the Java validation workflow adds the public Java panels and archives their outputs for inspection. It excludes the large forecast replay. Run the separate CPU recipe for that panel.

The offline CI job checks contracts, source isolation, immutable evidence, the historical prediction digest and the reversible deltas for compiler recovery and upstream SATD integration. The SATD delta records the Git invocation change from `66f0ee5`. The Java admissions panel imports only the SATD rules, which are identical to the original freeze.

The offline job does not download or retrain the large panels. `verify --compare` accepts a nonempty subset of recognized result filenames, rejects the archive itself, and requires exact normalized JSON equality except wall times and process memory. Inspect the count to establish coverage. The complete study has 19 receipts including forecasts. The archived results are now exposed. Use new projects or future windows for any new selection decision. Version a changed detector and run it beside this baseline. Do not refresh reference scores in place.

## Java-only packaging

This branch includes the Java analysis and the Java benchmark inputs and receipts. Some supporting modules have been trimmed to the Java paths used by this study. The original freeze and receipts are included for provenance. The branch checksum lists the adapted implementations separately from the original freeze. Historical references marked as local archives refer to the broader ground-truth worktree. The portable principal regression uses the existing Persistence calculation with archived Java observations. The broader native importer and deployed stack belong to the separate ground-truth worktree.
