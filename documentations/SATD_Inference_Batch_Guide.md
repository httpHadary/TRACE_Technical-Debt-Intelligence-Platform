# SATD Inference Guide

How to run the CodeBERT SATD (Self-Admitted Technical Debt) model with the scripts in `ai-service/app/satd/`:

- `satd_inference.py` classifies **one** source-code comment and prints one JSON object in the canonical TRACE SATD evidence format.
- `satd_batch.py` classifies **every comment in a CSV file** and writes all results to one JSON file (see [section 7](#7-batch-prediction-from-a-csv-file-satd_batchpy)).

Both scripts load the published model from Hugging Face by default.

---

## 1. What the scripts do

- Load the fine-tuned model `ahmedamirahmed/codebert-satd-multiclass` from Hugging Face, or from a local folder if you pass `--model-path`.
- Classify a comment into six classes and derive the binary SATD decision.
- Print a canonical evidence record to **stdout** (JSON only).
- Print errors as JSON to **stderr** and exit with code `1`.

The model only sees the comment text. Repository metadata is not predicted. It is copied into the output only if you pass it in, and is `null` otherwise.

---

## 2. Install

From `ai-service/`:

```bash
pip install -r requirements.txt
```

The SATD scripts need `torch`, `transformers` and `huggingface-hub`, which are listed in that file. To install only those:

```bash
pip install torch transformers huggingface-hub
```

A GPU is used automatically if CUDA is available. Otherwise inference runs on CPU, which is fine for single comments.

---

## 3. Where the model comes from

By default the scripts download the model from https://huggingface.co/ahmedamirahmed/codebert-satd-multiclass

- **Subfolder.** The model files are in the `codebert_cppsatd_multiclass` subfolder of the repository, not at its root. The scripts handle this automatically.
- **No login.** The repository is public, so no token is needed.
- **First run.** The first run downloads the model weights (about 499 MB) and caches them on your computer. Later runs use the cache and start much faster.
- **Offline.** After the first download, set `HF_HUB_OFFLINE=1` to run without network access.
- **Windows warning.** Hugging Face may print a long `UserWarning` about symlinks. It is harmless: files are still cached, using slightly more disk space. Set `HF_HUB_DISABLE_SYMLINKS_WARNING=1` to hide it.
- **Pinning a version.** Pass `--revision COMMIT_HASH` to use an exact version of the model, so results do not change if the repository is updated.

Nothing needs to be committed to Git. Model weights are never stored in this repository.

### Using a local model instead

Pass `--model-path` with a folder that contains at least:

| File | Required |
|---|---|
| `config.json` | Yes |
| `tokenizer_config.json` | Yes |
| `model.safetensors` or `pytorch_model.bin` | Yes (one of them) |

A local model is loaded without any network access.

---

## 4. Run it

Run all commands from `ai-service/app/satd/`.

### Classify one comment

```bash
python satd_inference.py --comment "TODO: Remove this dependency cycle"
```

### Run the built-in example

```bash
python satd_inference.py
```

Without `--comment`, the script classifies a built-in example comment.

### Include repository metadata

When the repository mining components know where the comment came from, pass it in:

```bash
python satd_inference.py \
  --comment "TODO: Remove this dependency cycle" \
  --repository-id "shop-backend" \
  --commit-sha "full-git-commit-sha" \
  --file-path "src/orders/OrderService.java" \
  --language "Java" \
  --line-start 142 \
  --line-end 143
```

PowerShell uses a backtick (`` ` ``) for line continuation, or put the command on one line. Never invent metadata values. Omit any you don't have, and they stay `null`.

### Use a local model folder

```bash
python satd_inference.py \
  --model-path path/to/codebert_cppsatd_multiclass \
  --comment "TODO: Remove this dependency cycle"
```

---

## 5. Arguments

| Argument | Default | Description |
|---|---|---|
| `--comment` | built-in example | Comment text to classify. Must not be empty. |
| `--model-path` | none | Local model folder. If omitted, the model is loaded from Hugging Face. |
| `--hf-model-id` | `ahmedamirahmed/codebert-satd-multiclass` | Hugging Face repository. |
| `--hf-subfolder` | `codebert_cppsatd_multiclass` | Subfolder that holds the model files. Use `root` if they are at the repository root. |
| `--revision` | latest | Pin an exact Hugging Face revision (branch, tag or commit hash). |
| `--satd-id` | generated | Use an existing SATD ID instead of generating one. |
| `--repository-id` | `null` | Repository identifier from the scanner. |
| `--commit-sha` | `null` | Full commit SHA from the scanner. |
| `--file-path` | `null` | Source file path from the scanner. |
| `--language` | `null` | Programming language from the scanner. |
| `--line-start` | `null` | First line of the comment. |
| `--line-end` | `null` | Last line of the comment. |
| `--max-length` | `256` | Maximum token length. Longer comments are truncated. |
| `--remediation-minutes` | `null` | Reviewed estimate. The model never generates this. |

---

## 6. Output

### A comment with SATD

```json
{
  "satd_id": "satd-3f9a1c7b2e41",
  "repository_id": null,
  "commit_sha": null,
  "file_path": null,
  "language": null,
  "line_start": null,
  "line_end": null,
  "comment": "TODO: Remove this dependency cycle",
  "classification": {
    "label": "SATD",
    "category": "DESIGN",
    "score": 0.92,
    "score_type": "uncalibrated_model_score"
  },
  "evidence": {
    "explanation": null,
    "source": "SOURCE_COMMENT"
  },
  "review_status": "DETECTED_UNVERIFIED",
  "remediation_minutes": null
}
```

The values above are illustrative. Your `satd_id` and `score` will differ.

### A comment without SATD

```json
{
  "classification": {
    "label": "NON_SATD",
    "category": null,
    "score": 0.99,
    "score_type": "uncalibrated_model_score"
  },
  "review_status": "NOT_DETECTED_UNVERIFIED"
}
```

(Other fields are the same as above and omitted here.)

### Field reference

| Field | Meaning |
|---|---|
| `satd_id` | `satd-` followed by 12 hex characters of a SHA-256 hash of the comment and the supplied metadata. The same input always gives the same ID. It is a temporary ID for testing. |
| `classification.label` | `SATD` or `NON_SATD`. |
| `classification.category` | `DESIGN`, `REQUIREMENT`, `DEFECT`, `TEST` or `DOCUMENTATION`. `null` for `NON_SATD`. |
| `classification.score` | Probability of the **predicted** class, rounded to 6 decimals. |
| `classification.score_type` | Always `uncalibrated_model_score`. |
| `evidence.explanation` | Always `null`. The model produces no explanation. |
| `review_status` | `DETECTED_UNVERIFIED` or `NOT_DETECTED_UNVERIFIED`. A person has not reviewed either. |

### How to read `score`

`score` is the model's confidence in whatever class it chose. For `NON_SATD`, a score of `0.99` means it is very sure the comment is **not** debt. It is not the probability of SATD. The score is a raw softmax value, not a calibrated probability, so treat it as a ranking signal rather than a guarantee.

### Category mapping

| Model label | Output `category` |
|---|---|
| `NON-SATD` | `null` (`label` is `NON_SATD`) |
| `DESIGN/CODE DEBT` | `DESIGN` |
| `REQUIREMENT` | `REQUIREMENT` |
| `DEFECT` | `DEFECT` |
| `TEST` | `TEST` |
| `DOCUMENTATION` | `DOCUMENTATION` |

---

## 7. Batch prediction from a CSV file (`satd_batch.py`)

`satd_batch.py` classifies every comment in a CSV file and writes all results to one JSON file. It imports `SATDPredictor` and `build_output_record` from `satd_inference.py`, so both files must be in the same folder.

### Run it

From `ai-service/app/satd/`:

```powershell
# Quick test on the first 50 rows
python satd_batch.py --input path\to\comment.csv --limit 50

# Full run, writing the output outside the repository
python satd_batch.py --input path\to\comment.csv --output path\to\comment_predictions.json
```

`--input` must be the CSV **file**, not the folder that contains it. If you pass a folder, the script stops and shows the file path it expects.

The defaults are relative to the **current folder** (`BASE_DIRECTORY = Path(".")` in the `CONFIG` block of the script):

| Setting | Default |
|---|---|
| `--input` | `comment.csv` in the current folder |
| `--output` | `comment_predictions.json` in the current folder |
| `--model-path` | none (loads from Hugging Face) |
| `--hf-model-id`, `--hf-subfolder`, `--revision` | same as [section 5](#5-arguments) |
| `--comment-column` | `comment` (use `commenttext` for `cppsatd.csv`) |
| `--max-length` | `256` |
| `--limit` | all rows |

Avoid committing machine-specific absolute paths. Pass paths as arguments instead.

### Output

```json
{
  "generated_at": "2026-12-06T10:15:00+00:00",
  "input_file": "comment.csv",
  "model_path": "huggingface:ahmedamirahmed/codebert-satd-multiclass/codebert_cppsatd_multiclass",
  "comment_column": "comment",
  "reference_columns": ["satd", "type"],
  "results": [
    {
      "row_index": 0,
      "evidence": { "...canonical evidence record, same as section 6..." },
      "reference": { "satd": "yes", "type": "design" },
      "error": null
    }
  ],
  "summary": {
    "rows": 1,
    "satd": 1,
    "non_satd": 0,
    "failed_or_skipped": 0,
    "satd_by_category": { "DESIGN": 1 },
    "complete": true
  }
}
```

| Field | Meaning |
|---|---|
| `model_path` | Where the model was loaded from: a local folder, or `huggingface:<repository>/<subfolder>` (plus `@<revision>` if pinned). |
| `row_index` | Zero-based row position in the CSV, excluding the header. |
| `evidence` | The canonical record from `satd_inference.py`, unchanged. `null` if the row failed. |
| `reference` | The other CSV columns (for `comment.csv`: `satd`, `type`). Copied for evaluation only. |
| `error` | `null`, or the reason the row failed (for example `empty comment`). |
| `summary.complete` | `false` if the run was interrupted with `Ctrl+C`. |

### Behavior

- **No leakage.** Only the comment column goes to the model. Label columns such as `satd`, `type` or `annotation` are copied into `reference` and never used as input.
- **Metadata columns.** If the CSV has `repository_id`, `commit_sha`, `file_path`, `language`, `line_start` or `line_end`, they are copied into `evidence`. Missing ones stay `null`.
- **Bad rows do not stop the run.** Empty or failing rows get `"evidence": null` and an `error` message.
- **Streaming.** Records are written one at a time, so large files do not need to fit in memory.
- **Safe interruption.** `Ctrl+C` closes the JSON file correctly and records `"complete": false`.

### Limits

- **One comment at a time.** The model is loaded once, but comments are not grouped into batches, so large CSVs are slow, especially on CPU. Run `--limit 500`, time it, and multiply to estimate the full run.
- **Large output.** Each record holds the full evidence object, so the JSON is usually larger than the CSV.
- **Keep outputs out of Git.** By default the output is written to the folder you run from. Use `--output` with a path outside the repository, or add `comment_predictions.json` to `.gitignore`.
- **`cppsatd.csv` is training data.** Accuracy measured on it is optimistic. Use `comment.csv` for an independent check.

---

## 8. Use it from Python

Import the classes directly to load the model once and classify many comments:

```python
from satd_inference import SATDPredictor, build_output_record

predictor = SATDPredictor()  # loads from Hugging Face; pass model_path=Path(...) for a local folder

record = build_output_record(
    predictor=predictor,
    comment="FIXME: This workaround breaks on nested templates",
    repository_id="shop-backend",
    file_path="src/parser.cpp",
    line_start=88,
    line_end=88,
)

print(record["classification"])
```

Loading the model takes seconds, so create `SATDPredictor` once and reuse it. Running the command line script for every comment reloads the model each time. `satd_batch.py` already follows this pattern for CSV files.

This example works from `ai-service/app/satd/`, or with that folder on `PYTHONPATH`. From other service code, import it with the path that matches how the service organizes its modules, for example `from app.satd.satd_inference import SATDPredictor, build_output_record` when running from `ai-service/`.

---

## 9. Errors

On failure the script prints JSON to **stderr**, prints nothing useful to stdout, and exits with code `1`:

```json
{
  "error": {
    "type": "FileNotFoundError",
    "message": "config.json was not found at ... on Hugging Face."
  }
}
```

| Error | Likely cause |
|---|---|
| `FileNotFoundError: config.json was not found at ... on Hugging Face` | Wrong `--hf-subfolder`, or the repository layout changed. The message lists the files at the repository root. |
| `OSError: Could not load the model from Hugging Face` | No internet on the first run, a wrong `--hf-model-id`, or an incomplete download. The original error is included. |
| `FileNotFoundError: Model directory was not found` | Wrong `--model-path`. |
| `FileNotFoundError: ... missing config.json` | The local model folder is incomplete. |
| `FileNotFoundError: No model weights were found` | `model.safetensors` / `pytorch_model.bin` missing in the local folder. |
| `ValueError: The comment cannot be empty.` | Empty or whitespace-only `--comment`. |
| `ValueError: Expected exactly one NON-SATD class` | The model's `id2label` doesn't contain a single NON-SATD class. |

Another service can call the script, parse stdout as JSON when the exit code is `0`, and read stderr when it isn't.

---

## 10. Known issues

1. **No true batching.** `satd_inference.py` handles one comment per call. `satd_batch.py` loads the model once but still classifies one comment at a time, so very large CSVs take a long time. Grouping several comments per forward pass is future work.
2. **First run needs internet.** The model is downloaded once (about 499 MB). Offline machines need either a populated cache or a local model folder with `--model-path`.
3. **The model layout is hard-coded.** The default subfolder is `codebert_cppsatd_multiclass`. If the files move to the Hugging Face repository root, update `DEFAULT_MODEL_SUBFOLDER` in `satd_inference.py`, or pass `--hf-subfolder root`.
4. **`satd_batch.py` imports `satd_inference` by plain name.** It works when run from its own folder. Importing `satd_batch` as part of a package (for example `app.satd.satd_batch`) would need that import changed to a relative one.
5. **Not a tracker.** The scripts classify single comments. Matching SATD across commits, aging and lifecycle tracking (US-11.2) are not implemented.

---

## 11. Reference

- Model: https://huggingface.co/ahmedamirahmed/codebert-satd-multiclass
- Dataset: https://www.kaggle.com/datasets/ahmedamir7/codebert-satd-multiclass-datasets
- Training and evaluation details: `ai-service/app/satd/README.md`
- Scripts: `ai-service/app/satd/satd_inference.py`, `ai-service/app/satd/satd_batch.py`