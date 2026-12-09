# SATD Inference Guide

How to run the CodeBERT SATD (Self-Admitted Technical Debt) model with `ai-service/satd/satd_inference.py`.

The script takes one source-code comment, classifies it, and prints one JSON object in the canonical TRACE SATD evidence format.

To classify a whole CSV file, use `ai-service/satd/satd_batch.py` instead (see [section 7](#7-batch-prediction-from-a-csv-file-satd_batchpy)). It loads the model once and writes every result to one JSON file.

---

## 1. What the script does

- Loads a **local** copy of the fine-tuned model (`ahmedamirahmed/codebert-satd-multiclass`).
- Classifies one comment into six classes and derives the binary SATD decision.
- Prints a canonical evidence record to **stdout** (JSON only).
- Prints errors as JSON to **stderr** and exits with code `1`.

The script does **not** download the model. It loads files from disk only (`local_files_only=True`), so the model must be downloaded first (step 3).

The model only sees the comment text. Repository metadata is not predicted. It is copied into the output only if you pass it in, and is `null` otherwise.

---

## 2. Install

```bash
pip install transformers torch safetensors
```

A GPU is used automatically if CUDA is available. Otherwise inference runs on CPU, which is fine for single comments.

---

## 3. Download the model

The published model is at https://huggingface.co/ahmedamirahmed/codebert-satd-multiclass

Download it once into a local folder:

```python
from huggingface_hub import snapshot_download

snapshot_download(
    repo_id="ahmedamirahmed/codebert-satd-multiclass",
    local_dir="ai-service/satd/model",
)
```

`huggingface_hub` is installed together with `transformers`.

The folder must contain at least:

| File | Required |
|---|---|
| `config.json` | Yes |
| `tokenizer_config.json` | Yes |
| `model.safetensors` or `pytorch_model.bin` | Yes (one of them) |

Model weights are large and must **not** be committed to Git. Add the download folder to `.gitignore`:

```gitignore
ai-service/satd/model/
```

---

## 4. Run it

Run all commands from `ai-service/satd/`.

### Classify one comment

```bash
python satd_inference.py \
  --model-path model \
  --comment "TODO: Remove this dependency cycle"
```

PowerShell uses a backtick for line continuation:

```powershell
python satd_inference.py `
  --model-path model `
  --comment "TODO: Remove this dependency cycle"
```

Or on a single line:

```powershell
python satd_inference.py --model-path model --comment "TODO: Remove this dependency cycle"
```

### Run the built-in example

```bash
python satd_inference.py --model-path model
```

Without `--comment`, the script classifies a built-in example comment.

### Include repository metadata

When the repository mining components know where the comment came from, pass it in:

```bash
python satd_inference.py \
  --model-path model \
  --comment "TODO: Remove this dependency cycle" \
  --repository-id "shop-backend" \
  --commit-sha "full-git-commit-sha" \
  --file-path "src/orders/OrderService.java" \
  --language "Java" \
  --line-start 142 \
  --line-end 143
```

Never invent these values. Omit any you don't have, and they stay `null`.

---

## 5. Arguments

| Argument | Default | Description |
|---|---|---|
| `--comment` | built-in example | Comment text to classify. Must not be empty. |
| `--model-path` | see note below | Local model directory. |
| `--satd-id` | generated | Use an existing SATD ID instead of generating one. |
| `--repository-id` | `null` | Repository identifier from the scanner. |
| `--commit-sha` | `null` | Full commit SHA from the scanner. |
| `--file-path` | `null` | Source file path from the scanner. |
| `--language` | `null` | Programming language from the scanner. |
| `--line-start` | `null` | First line of the comment. |
| `--line-end` | `null` | Last line of the comment. |
| `--max-length` | `256` | Maximum token length. Longer comments are truncated. |
| `--remediation-minutes` | `null` | Reviewed estimate. The model never generates this. |

> **Always pass `--model-path`.** The built-in default is computed relative to the script's old location in `models/satd-codebert/notebooks/`. After the move to `ai-service/satd/`, it points to a folder that doesn't exist. See [Known issues](#10-known-issues).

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

From `ai-service/satd/`:

```powershell
# Quick test on the first 500 rows
python satd_batch.py --input path\to\comment.csv --model-path model --limit 500

# Full run
python satd_batch.py --input path\to\comment.csv --model-path model --output path\to\comment_predictions.json
```

With no arguments, the script uses the `CONFIG` block at the top of the file. `BASE_DIRECTORY` is empty by default, which means the **current folder**, so the defaults are:

| Setting | Default |
|---|---|
| `--input` | `comment.csv` in the current folder |
| `--model-path` | `outputs/codebert_cppsatd_multiclass` in the current folder |
| `--output` | `comment_predictions.json` in the current folder |
| `--comment-column` | `comment` (use `commenttext` for `cppsatd.csv`) |
| `--max-length` | `256` |
| `--limit` | all rows |

Set `BASE_DIRECTORY` in the file to the folder that holds your data and model, or pass the arguments explicitly. Avoid committing machine-specific absolute paths.

### Output

```json
{
  "generated_at": "2026-12-06T10:15:00+00:00",
  "input_file": "comment.csv",
  "model_path": "model",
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
from pathlib import Path
from satd_inference import SATDPredictor, build_output_record

predictor = SATDPredictor(
    model_path=Path("model"),
    max_length=256,
)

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

Run this from `ai-service/satd/`, or add that folder to `PYTHONPATH`.

---

## 9. Errors

On failure the script prints JSON to **stderr**, prints nothing useful to stdout, and exits with code `1`:

```json
{
  "error": {
    "type": "FileNotFoundError",
    "message": "Model directory was not found: ..."
  }
}
```

| Error | Likely cause |
|---|---|
| `FileNotFoundError: Model directory was not found` | Wrong `--model-path`, or the model wasn't downloaded. |
| `FileNotFoundError: ... missing config.json` | Incomplete download. |
| `FileNotFoundError: No model weights were found` | `model.safetensors` / `pytorch_model.bin` missing. |
| `ValueError: The comment cannot be empty.` | Empty or whitespace-only `--comment`. |
| `ValueError: Expected exactly one NON-SATD class` | The model's `id2label` doesn't contain a single NON-SATD class. |

Another service can call the script, parse stdout as JSON when the exit code is `0`, and read stderr when it isn't.

---

## 10. Known issues

1. **Default model path is wrong after the move.** `PROJECT_DIRECTORY` is `Path(__file__).resolve().parent.parent`. In `ai-service/satd/` that is `ai-service/`, so the default model path is `ai-service/outputs/codebert_cppsatd_multiclass`. Pass `--model-path`, or change these lines in the script:
   ```python
   PROJECT_DIRECTORY = Path(__file__).resolve().parent
   DEFAULT_MODEL_PATH = PROJECT_DIRECTORY / "model"
   ```
2. **The docstring and path comments still say `test_model.py`.** Update them to `satd_inference.py`.
3. **No true batching.** `satd_inference.py` handles one comment per call. `satd_batch.py` loads the model once but still classifies one comment at a time, so very large CSVs take a long time. Grouping several comments per forward pass is future work.
4. **Not a tracker.** The script classifies a single comment. Matching SATD across commits, aging and lifecycle tracking (US-11.2) are not implemented.

---

## 11. Reference

- Model: https://huggingface.co/ahmedamirahmed/codebert-satd-multiclass
- Dataset: https://www.kaggle.com/datasets/ahmedamir7/codebert-satd-multiclass-datasets
- Training and evaluation details: `ai-service/satd/README.md`
- Batch script: `ai-service/satd/satd_batch.py`