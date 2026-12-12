# SATD Detection and Classification Using CodeBERT

This module fine-tunes **Microsoft CodeBERT** to detect and classify **Self-Admitted Technical Debt (SATD)** in source-code comments. It is part of the TRACE Technical Debt Intelligence Platform.

The model performs three related tasks:

1. **Multiclass SATD classification**
   - NON-SATD
   - Design/Code Debt
   - Requirement Debt
   - Defect Debt
   - Test Debt
   - Documentation Debt

2. **Binary SATD detection** (derived from the multiclass output)
   - SATD
   - NO SATD

3. **Canonical SATD evidence emission** for the TRACE platform

Two scripts are provided for inference:

- `satd_inference.py` classifies **one comment** and prints a canonical evidence record.
- `satd_batch.py` classifies **every comment in a CSV file** and writes the results to one JSON file.

Both scripts load the published model from Hugging Face by default. A local model folder can be used instead with `--model-path`.

The model is trained and evaluated internally on a large multiclass dataset, then evaluated on a separate binary-labeled comments dataset.

---

## Quick Links

### Dataset

The dataset used in this project is publicly available on Kaggle:

**CodeBERT SATD Multiclass Datasets**

https://www.kaggle.com/datasets/ahmedamir7/codebert-satd-multiclass-datasets

| File | Purpose |
|--------|--------|
| `cppsatd.csv` | Multiclass SATD training, validation, and testing dataset |
| `comment.csv` | Independent binary SATD evaluation dataset |

### Trained Model

The final fine-tuned model is publicly available on Hugging Face:

**CodeBERT SATD Multiclass**

https://huggingface.co/ahmedamirahmed/codebert-satd-multiclass

The published model includes:

- Fine-tuned CodeBERT weights
- Tokenizer files
- Label mappings
- Configuration files
- Evaluation artifacts

---

## Project Objectives

The project was developed to address limitations found in an earlier binary SATD classifier.

The earlier model achieved high accuracy but suffered from lower SATD recall because the dataset was strongly imbalanced toward NON-SATD comments.

The updated workflow improves the experiment by:

- Using a larger multiclass SATD dataset
- Fine-tuning `microsoft/codebert-base`
- Increasing the maximum sequence length from 128 to 256 tokens
- Applying class-weighted loss
- Supporting weighted cross-entropy and weighted focal loss
- Selecting the best checkpoint using validation macro F1
- Reporting per-class precision, recall, and F1
- Deriving binary SATD predictions from the multiclass outputs
- Evaluating the final model on a separate binary SATD dataset
- Saving the trained model, reports, predictions, and errors
- Emitting detections in the canonical TRACE evidence schema

---

## Model

```text
microsoft/codebert-base
```

CodeBERT is based on the RoBERTa architecture and is pretrained on natural language and programming-language data.

The pretrained encoder is reused, while a new six-class classification head is learned during fine-tuning.

### Model Configuration

| Setting | Value |
|---|---:|
| Base model | `microsoft/codebert-base` |
| Maximum sequence length | 256 tokens |
| Number of output classes | 6 |
| Task type | Single-label multiclass classification |
| Learning rate | `2e-5` |
| Weight decay | `0.01` |
| Maximum epochs | 5 |
| Training batch size | 8 |
| Evaluation batch size | 16 |
| Gradient accumulation steps | 2 |
| Effective batch size | 16 |
| Warmup ratio | 10% |
| Early-stopping patience | 2 |
| Random seed | 42 |
| Main selection metric | Validation macro F1 |

Mixed precision is selected automatically:

- FP16 is used on compatible GPUs such as NVIDIA T4 and P100.
- BF16 is used when the active GPU explicitly supports it.

---

## Datasets

### 1. Multiclass Training Dataset

```text
cppsatd.csv
```

The important columns are:

| Column | Purpose |
|---|---|
| `commenttext` | Source-code comment given to CodeBERT |
| `annotation` | Multiclass target label |
| `projectname` | Optional repository identifier |

The final configuration uses:

```python
TEXT_COLUMN = "commenttext"
LABEL_COLUMN = "annotation"
GROUP_COLUMN = None
```

The model receives only the source-code comment text as input.

### 2. External Binary Testing Dataset

```text
comment.csv
```

The important columns are:

| Column | Purpose |
|---|---|
| `comment` | Comment passed to the trained model |
| `satd` | Ground-truth binary label used only for evaluation |
| `type` | Existing debt-type information excluded from model input |

During external testing, the `satd` and `type` columns are explicitly hidden from the model to prevent target leakage.

The trained model receives only:

```text
comment
```

The original `satd` column is preserved separately and used after prediction to calculate binary evaluation metrics.

---

## Dataset Access

Dataset URL:

https://www.kaggle.com/datasets/ahmedamir7/codebert-satd-multiclass-datasets

The dataset package contains:

```text
cppsatd.csv
comment.csv
```

Download it from the Kaggle page, or with the Kaggle CLI:

```bash
kaggle datasets download -d ahmedamir7/codebert-satd-multiclass-datasets --unzip -p data/
```

Dataset files are not stored in this repository.

---

## Target Classes

The multiclass model uses the following fixed label order:

```text
0 → NON-SATD
1 → DESIGN/CODE DEBT
2 → REQUIREMENT
3 → DEFECT
4 → TEST
5 → DOCUMENTATION
```

The fixed order is stored in the model configuration and in:

```text
label_mapping.json
```

### Label Standardization

The preprocessing pipeline standardizes alternative labels before training.

Examples include:

```text
non satd            → NON-SATD
no satd             → NON-SATD
design debt         → DESIGN/CODE DEBT
code debt           → DESIGN/CODE DEBT
requirement debt    → REQUIREMENT
defect debt         → DEFECT
bug debt            → DEFECT
test debt           → TEST
documentation debt  → DOCUMENTATION
```

The pipeline stops before training if unexpected or missing classes are detected.

---

## Data Preparation

The workflow performs the following preprocessing steps:

1. Loads the CSV file.
2. Keeps the comment, label, and optional repository columns.
3. Removes records with missing comments or labels.
4. Converts comments and labels to strings.
5. Normalizes repeated whitespace.
6. Removes empty comments.
7. Removes exact duplicate comment-label pairs.
8. Standardizes label names.
9. Validates the six expected classes.
10. Assigns deterministic integer label IDs.
11. Creates stratified training, validation, and test partitions.

### Dataset Split

The default split is:

- 70% training
- 15% validation
- 15% test

The split is stratified using the multiclass target, preserving the class distribution as closely as possible.

```python
TEST_SIZE = 0.15
VALIDATION_SIZE = 0.15
SEED = 42
```

An optional repository-aware split is also implemented. When enabled, complete repositories are placed in separate partitions to provide a stronger cross-project generalization test.

```python
USE_GROUP_SPLIT = False
```

---

## Tokenization

Comments are tokenized using the CodeBERT tokenizer.

```python
MAX_LENGTH = 256
```

The tokenizer applies:

- CodeBERT subword tokenization
- Special tokens
- Truncation at 256 tokens
- Dynamic batch padding

Dynamic padding is performed by `DataCollatorWithPadding`, so each batch is padded only to its longest sequence rather than padding the entire dataset to 256 tokens.

A token-length analysis is performed on up to 50,000 randomly sampled comments. It reports:

- Median length
- 75th, 90th, 95th, and 99th percentiles
- Maximum length
- Percentage longer than 128 tokens
- Percentage longer than 256 tokens

This analysis supports the decision to increase the maximum sequence length from 128 to 256.

---

## Handling Class Imbalance

The dataset contains a dominant NON-SATD class and significantly smaller SATD classes.

The workflow calculates class weights using the training partition only. Validation and test labels are not used when calculating weights.

Three weighting strategies are supported:

### Square-Root Inverse Frequency

```python
WEIGHT_STRATEGY = "sqrt"
```

This is the recommended baseline. It reduces majority-class dominance without assigning excessively large weights to very small classes.

### Balanced Inverse Frequency

```python
WEIGHT_STRATEGY = "balanced"
```

This applies full inverse-frequency correction and may improve minority recall, but it can overcorrect when some classes are extremely rare.

### Effective-Number Weighting

```python
WEIGHT_STRATEGY = "effective"
```

This uses the effective number of samples to calculate long-tail class weights.

The final weights are:

1. Normalized to have an average near 1
2. Clipped to a configurable range

```python
MIN_CLASS_WEIGHT = 0.25
MAX_CLASS_WEIGHT = 10.0
```

The calculated values are stored in:

```text
class_weights.csv
```

---

## Supported Loss Functions

The custom `ImbalanceAwareTrainer` supports two loss functions.

### Weighted Cross-Entropy

```python
LOSS_TYPE = "weighted_ce"
```

This is the recommended first experiment and the configured loss in the final workflow.

### Weighted Focal Loss

```python
LOSS_TYPE = "weighted_focal"
FOCAL_GAMMA = 2.0
```

Focal loss reduces the contribution of easy examples and focuses training on harder or misclassified samples.

---

## Recommended Experiments

For a fair comparison, keep the data split, seed, model, sequence length, learning rate, batch size, and number of epochs unchanged.

Change only the class-weight strategy and loss function.

| Experiment | Weight strategy | Loss |
|---|---|---|
| A | `sqrt` | `weighted_ce` |
| B | `balanced` | `weighted_ce` |
| C | `sqrt` | `weighted_focal` |

The recommended starting experiment is:

```python
WEIGHT_STRATEGY = "sqrt"
LOSS_TYPE = "weighted_ce"
```

Compare the experiments using validation macro F1 and minority-class recall rather than overall accuracy.

Each experiment must start from a fresh copy of `microsoft/codebert-base`. A model already fine-tuned in a previous experiment must not be reused as the starting point for another loss comparison.

---

## Training

The model is trained using the Hugging Face `Trainer` API through a custom imbalance-aware trainer.

The training workflow includes:

- Class-weighted loss
- Gradient accumulation
- Mixed-precision training
- Periodic validation
- Periodic checkpoint saving
- Early stopping
- Best-checkpoint restoration
- Macro F1 model selection
- Automatic compatibility handling for different Transformers versions

Warmup steps are calculated manually from:

```text
number of training examples
training batch size
gradient accumulation steps
number of epochs
warmup ratio
```

This avoids compatibility problems with Transformers versions that do not accept `warmup_ratio` directly.

### Training Output Directory

The final model and tokenizer are saved to:

```text
outputs/codebert_cppsatd_multiclass
```

```python
trainer.save_model(OUTPUT_DIR)
tokenizer.save_pretrained(OUTPUT_DIR)
```

---

## Multiclass Evaluation

The internal test set is evaluated as a six-class classification task.

The workflow reports:

- Accuracy
- Balanced accuracy
- Macro precision, recall, and F1
- Weighted precision, recall, and F1
- Per-class precision, recall, and F1
- Raw confusion matrix
- Row-normalized confusion matrix

### Why Macro F1 Is the Main Metric

Overall accuracy can be dominated by the large NON-SATD class.

Macro F1 calculates the F1 score independently for every class and gives all classes equal importance. It is therefore more suitable for selecting a model on this imbalanced multiclass problem.

---

## Derived Binary Evaluation

The six-class predictions are converted into a binary SATD decision.

```text
NON-SATD      → NO SATD
Any debt type → SATD
```

The resulting binary evaluation reports:

- NO SATD precision, recall, and F1
- SATD precision, recall, and F1
- Accuracy
- Balanced accuracy
- Binary confusion matrix
- SATD PR-AUC

This makes it possible to compare the multiclass model with the earlier binary SATD classifier.

---

## External Evaluation on `comment.csv`

The trained multiclass model is applied to the independent `comment.csv` dataset.

### Leakage Prevention

The following columns are removed from model input:

```text
satd
type
```

Only the `comment` column is tokenized and passed to CodeBERT.

The hidden `satd` label is restored only after inference for binary evaluation.

### Batch Inference

Predictions are generated in GPU batches:

```python
INFERENCE_BATCH_SIZE = 32
```

If GPU memory is insufficient, the value can be reduced to 16 or 8.

### External Prediction Outputs

For each valid comment, the workflow generates:

- `predicted_satd`
- `predicted_satd_type`
- `prediction_confidence`
- `satd_probability`
- `non_satd_probability`
- One probability column for each multiclass category
- Normalized actual binary SATD label
- Whether the prediction was correct
- Error type for incorrect predictions

The binary result is generated using:

```text
Predicted NON-SATD → no
Predicted debt type → yes
```

---

## Error Analysis

The workflow saves and analyzes incorrectly classified examples.

### Multiclass Error Analysis

The internal test output includes:

- Original comment
- True class
- Predicted class
- Confidence
- Probability for every class
- Correct/incorrect indicator

The most frequent true-class and predicted-class confusion pairs are also calculated.

### Binary Error Analysis

Binary errors are divided into:

```text
False Negative: missed SATD
False Positive: predicted SATD
```

False negatives are especially important because they represent technical-debt comments missed by the model.

---

## Saved Files

The model directory can contain:

```text
codebert_cppsatd_multiclass/
├── config.json
├── model.safetensors
├── tokenizer.json
├── tokenizer_config.json
├── special_tokens_map.json
├── vocab.json
├── merges.txt
├── label_mapping.json
├── class_weights.csv
├── train_results.json
├── validation_results.json
├── test_results.json
├── trainer_state.json
├── test_classification_report.txt
├── test_classification_report.csv
├── test_predictions.csv
├── test_misclassifications.csv
├── binary_satd_classification_report.txt
├── satd_binary_predictions.csv
└── satd_binary_errors.csv
```

Depending on the active Transformers version, model weights may be saved as `model.safetensors` or `pytorch_model.bin`.

For inference-only distribution, only the model weights, `config.json`, tokenizer files, and `label_mapping.json` are required. Optimizer and scheduler states are needed only to resume interrupted training.

---

## Using the Published Hugging Face Model

The final model is available at:

https://huggingface.co/ahmedamirahmed/codebert-satd-multiclass

The model files are stored in the `codebert_cppsatd_multiclass` **subfolder** of the repository, not at its root. When loading the model directly with `transformers`, pass `subfolder="codebert_cppsatd_multiclass"`. The inference scripts do this automatically.

The repository is public, so no login or token is needed. The first load downloads the model weights (about 499 MB) and later loads use the local cache.

### Install Dependencies

```bash
pip install transformers torch huggingface-hub
```

### Load the Published Model

```python
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
)

MODEL_ID = "ahmedamirahmed/codebert-satd-multiclass"
SUBFOLDER = "codebert_cppsatd_multiclass"

tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, subfolder=SUBFOLDER)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID, subfolder=SUBFOLDER)

print(model.config.id2label)
```

### Load a Local Copy

```python
import torch

from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
)

MODEL_PATH = "path/to/codebert_cppsatd_multiclass"

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_PATH).to(device)
model.eval()

print("Labels:", model.config.id2label)
```

### Predicting One Comment

```python
import torch


def predict_satd_type(comment):
    comment = str(comment).strip()

    if not comment:
        raise ValueError("The comment cannot be empty.")

    encoded_comment = tokenizer(
        comment,
        return_tensors="pt",
        truncation=True,
        max_length=256,
        padding=True,
    )

    encoded_comment = {
        key: value.to(model.device)
        for key, value in encoded_comment.items()
    }

    with torch.no_grad():
        logits = model(**encoded_comment).logits
        probabilities = torch.softmax(logits, dim=-1)[0]

    predicted_id = int(probabilities.argmax().item())
    predicted_label = model.config.id2label[predicted_id]

    all_probabilities = {
        model.config.id2label[class_id]: float(probability.item())
        for class_id, probability in enumerate(probabilities)
    }

    non_satd_probability = all_probabilities.get("NON-SATD", 0.0)

    return {
        "predicted_label": predicted_label,
        "confidence": float(probabilities[predicted_id].item()),
        "binary_satd": "no" if predicted_label == "NON-SATD" else "yes",
        "satd_probability": float(1.0 - non_satd_probability),
        "all_probabilities": all_probabilities,
    }
```

Example:

```python
example_comment = """
TODO: This workaround should be removed when the parser
supports nested template arguments correctly.
"""

print(predict_satd_type(example_comment))
```

---

## Binary SATD Mapping

The model predicts one of six classes:

| ID | Label |
|----|--------|
| 0 | NON-SATD |
| 1 | DESIGN/CODE DEBT |
| 2 | REQUIREMENT |
| 3 | DEFECT |
| 4 | TEST |
| 5 | DOCUMENTATION |

For binary SATD detection:

```text
NON-SATD      → NO SATD
Any debt type → SATD
```

---

## Canonical SATD Evidence Output

`satd_inference.py` loads the model, classifies comments, and emits each detection as canonical SATD evidence JSON for the TRACE platform.

```json
{
  "satd_id": "satd-0001",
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

The model only knows the comment text, the predicted category, and the score. Repository metadata (`repository_id`, `commit_sha`, `file_path`, `language`, `line_start`, `line_end`) is supplied later by the repository mining components. When it is unavailable, the fields are `null` and are never fabricated.

The `score` is an uncalibrated model probability and should not be interpreted as a calibrated confidence.

The script generates `satd_id` as `satd-` followed by 12 hexadecimal characters of a SHA-256 hash of the comment and any supplied metadata. The same input always produces the same ID. It is a temporary ID for testing, and the persistence layer may replace it later.

### Running `satd_inference.py`

By default the script loads the model from Hugging Face (`ahmedamirahmed/codebert-satd-multiclass`, subfolder `codebert_cppsatd_multiclass`). The first run downloads the model files and caches them on your computer. Later runs use the cache and start much faster. The repository is public, so no login is needed.

Run it from the folder that contains the script:

```bash
python satd_inference.py --comment "TODO: Remove this dependency cycle"
```

To use a local model folder instead (no network access), pass `--model-path`. The folder must contain `config.json`, `tokenizer_config.json` and `model.safetensors` (or `pytorch_model.bin`):

```bash
python satd_inference.py \
  --model-path path/to/codebert_cppsatd_multiclass \
  --comment "TODO: Remove this dependency cycle"
```

In PowerShell, put the command on one line or use a backtick (`` ` ``) instead of `\` for line continuation.

Optional arguments:

| Argument | Description |
|---|---|
| `--comment` | Comment to classify. A built-in example is used if omitted. |
| `--model-path` | Local model folder. If omitted, the model is loaded from Hugging Face. |
| `--hf-model-id` | Hugging Face repository. Default `ahmedamirahmed/codebert-satd-multiclass`. |
| `--hf-subfolder` | Subfolder that holds the model files. Default `codebert_cppsatd_multiclass`. Use `root` if the files are at the repository root. |
| `--revision` | Pin an exact Hugging Face revision (branch, tag or commit hash) for reproducible results. |
| `--satd-id` | Use an existing SATD ID instead of generating one. |
| `--repository-id`, `--commit-sha`, `--file-path`, `--language` | Repository metadata supplied by the scanner. Left `null` if omitted. |
| `--line-start`, `--line-end` | First and last line of the comment. |
| `--max-length` | Maximum token length. Default `256`. |
| `--remediation-minutes` | Reviewed estimate. The model never generates it. |

Results go to standard output as JSON. Errors are printed to standard error as JSON, and the exit code is `1`.

#### Model download and cache

- The first run needs an internet connection. After that, the cached files are used.
- To run fully offline after the first download, set `HF_HUB_OFFLINE=1`.
- On Windows, Hugging Face may print a long `UserWarning` about symlinks. It is harmless: files are still cached, using slightly more disk space. Set `HF_HUB_DISABLE_SYMLINKS_WARNING=1` to hide it, or enable Windows Developer Mode.
- If the repository layout changes (for example, the files move to the repository root), update `DEFAULT_MODEL_SUBFOLDER` in `satd_inference.py`, or pass `--hf-subfolder`.

---

## Batch Prediction from a CSV File (`satd_batch.py`)

`satd_batch.py` classifies every comment in a CSV file and writes all results to a single JSON file. It imports `SATDPredictor` and `build_output_record` from `satd_inference.py`, so both files must be in the same folder. The model is loaded once, and the run does not reload it for every comment. Like `satd_inference.py`, it loads the model from Hugging Face by default.

### Quick start

Run from the folder that contains both scripts:

```bash
# Quick test on the first 50 rows
python satd_batch.py --input path/to/comment.csv --limit 50

# Full run, writing the output outside the repository
python satd_batch.py --input path/to/comment.csv --output path/to/comment_predictions.json
```

`--input` must be the CSV **file**, not the folder that contains it.

To use a local model folder instead of Hugging Face, add `--model-path path/to/codebert_cppsatd_multiclass`.

### Configuration

The `CONFIG` block defines `BASE_DIRECTORY`, which is `Path(".")` (the **current working folder**) by default. The input and output defaults resolve to:

| Setting | Default |
|---|---|
| Input CSV | `<BASE_DIRECTORY>/comment.csv` |
| Output JSON | `<BASE_DIRECTORY>/comment_predictions.json` |
| Model | Hugging Face (see below) |
| Comment column | `comment` |
| Maximum length | `256` |

Do not commit machine-specific absolute paths. Use the command-line arguments in shared code.

### Arguments

| Argument | Default | Description |
|---|---|---|
| `--input` | `comment.csv` in `BASE_DIRECTORY` | CSV file to classify. |
| `--output` | `comment_predictions.json` in `BASE_DIRECTORY` | JSON file to write. |
| `--model-path` | none | Local model folder. If omitted, the model is loaded from Hugging Face. |
| `--hf-model-id` | `ahmedamirahmed/codebert-satd-multiclass` | Hugging Face repository. |
| `--hf-subfolder` | `codebert_cppsatd_multiclass` | Subfolder that holds the model files. Use `root` if they are at the repository root. |
| `--revision` | latest | Pin an exact Hugging Face revision. |
| `--comment-column` | `comment` | Column that contains the comment text. For `cppsatd.csv` use `commenttext`. |
| `--max-length` | `256` | Maximum token length. Longer comments are truncated. |
| `--limit` | all rows | Only process the first N rows. |

### Output format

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
      "evidence": {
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
      },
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

The values above are illustrative.

| Field | Meaning |
|---|---|
| `row_index` | Zero-based position of the row in the CSV, excluding the header. |
| `evidence` | The canonical evidence record from `satd_inference.py`, unchanged. `null` if the row failed. |
| `reference` | The other CSV columns (for `comment.csv`: `satd` and `type`). Copied for evaluation only. |
| `error` | `null`, or the reason the row failed (for example `empty comment`). |
| `summary` | Totals and counts per category. `complete` is `false` if the run was interrupted. |

The `model_path` field records where the model was loaded from: a local folder path, or `huggingface:<repository>/<subfolder>` (with `@<revision>` when a revision is pinned).

### Behavior

- **No leakage.** Only the comment column is given to the model. Label columns such as `satd`, `type` or `annotation` are never model input.
- **Repository metadata.** If the CSV has `repository_id`, `commit_sha`, `file_path`, `language`, `line_start` or `line_end` columns, they are copied into `evidence`. Missing ones stay `null`.
- **Bad rows do not stop the run.** Empty or failing rows get `"evidence": null` and an `error` message.
- **Streaming output.** Records are written one at a time, so large files do not have to fit in memory.
- **Safe interruption.** Pressing `Ctrl+C` closes the JSON file correctly and sets `"complete": false` in the summary.
- **Long comments.** The CSV field-size limit is raised so very long comments do not crash the reader.
- **Clear path errors.** If `--input` is a folder instead of a CSV file, the script stops immediately and shows the file path it expects.

### Performance and limits

- The script classifies **one comment at a time**. The `INFERENCE_BATCH_SIZE` setting in [External Evaluation](#external-evaluation-on-commentcsv) belongs to the original evaluation workflow and does not apply here.
- Large files can take hours, especially on CPU. Time a `--limit 500` run and multiply to estimate the full duration.
- The output JSON is typically larger than the input CSV because each record contains the full evidence object.
- By default, the output is written in the folder the script is run from. Write large outputs outside the repository, or add `comment_predictions.json` to `.gitignore`, so they are not committed.
- `cppsatd.csv` is the model's **training data**, so accuracy measured on it is optimistic. Use `comment.csv` for independent evaluation.

---

## Installation

The SATD scripts need `torch`, `transformers` and `huggingface-hub`. They are listed in `ai-service/requirements.txt`:

```bash
cd ai-service
pip install -r requirements.txt
```

To install only what the SATD scripts need:

```bash
pip install torch transformers huggingface-hub
```

Training additionally uses `datasets`, `accelerate`, `scikit-learn`, and `pandas`.

---

## Recommended Hardware

Inference runs on CPU. A GPU is strongly recommended for training.

Suitable configurations include:

- NVIDIA T4
- NVIDIA P100
- Newer GPUs with BF16 support

For approximately 16 GB of GPU memory, begin with:

```python
TRAIN_BATCH_SIZE = 8
EVAL_BATCH_SIZE = 16
GRADIENT_ACCUMULATION_STEPS = 2
```

If CUDA runs out of memory:

```python
TRAIN_BATCH_SIZE = 4
EVAL_BATCH_SIZE = 8
GRADIENT_ACCUMULATION_STEPS = 4
USE_GRADIENT_CHECKPOINTING = True
```

This preserves an effective batch size of 16 while reducing peak GPU-memory usage.

---

## Reproducibility

The workflow fixes the random seed across:

- Python
- NumPy
- PyTorch
- CUDA
- Hugging Face Transformers
- Dataset splitting

```python
SEED = 42
```

For a fair comparison between experiments:

- Reuse the same train, validation, and test split
- Keep the seed unchanged
- Keep sequence length unchanged
- Keep learning rate and batch configuration unchanged
- Start from a fresh pretrained CodeBERT model
- Change only the class-weight or loss configuration being tested

---

## Important Limitations

1. **Class imbalance remains a central challenge.**
   Weighted loss reduces the effect of imbalance but does not create new information for rare classes.

2. **Very rare SATD categories may remain difficult to classify.**
   Per-class recall and F1 should always be inspected.

3. **Sequence truncation can remove useful information.**
   Comments longer than 256 tokens are truncated.

4. **Random splitting may overestimate cross-project generalization.**
   Repository-aware or leave-one-project-out evaluation provides a stronger test.

5. **Binary labels cannot fully validate SATD subtypes.**
   The external `comment.csv` dataset can verify SATD versus NO SATD, but subtype evaluation requires trusted multiclass labels.

6. **High-confidence predictions are not automatically correct.**
   Model-generated SATD subtypes should be manually reviewed before being reused as training labels.

7. **Scores are uncalibrated.**
   The emitted `score` is a raw softmax probability, not a calibrated confidence.

---

## Future Work

### SATD tracking (not part of this release)

The following capabilities are **not implemented yet** and are planned for later work:

- SATD matching across commits and snapshots
- SATD tracking across the repository history
- SATD aging
- SATD lifecycle tracking

The canonical schema already carries the identity fields that this work will need (`satd_id`, `repository_id`, `commit_sha`, `file_path`, `language`, `line_start`, `line_end`), but the matching logic is not yet implemented.

### Model improvements

- Leave-one-repository-out cross-validation
- Hierarchical classification:
  1. SATD versus NON-SATD
  2. SATD subtype classification
- Manual annotation of high-value external comments
- Active learning based on low-confidence and disagreement examples
- Controlled pseudo-labeling with manually verified SATD subtypes
- Confidence calibration
- Threshold optimization using the validation set
- Comparison with GraphCodeBERT and UniXcoder
- Inclusion of preceding and succeeding code context
- Hyperparameter optimization for focal-loss gamma
- Experiment tracking using MLflow or Weights & Biases
- True batched inference in `satd_batch.py` (several comments per forward pass) for faster CSV processing
- Automated unit and integration tests

---

## Project Structure

```text
ai-service/
├── requirements.txt         # includes torch, transformers, huggingface-hub
└── app/
    └── satd/
        ├── README.md
        ├── satd_inference.py    # Classify one comment, emit canonical evidence JSON
        ├── satd_batch.py        # Classify every comment in a CSV, write one JSON file
        └── .gitignore
```

Model weights, datasets and prediction outputs are not stored in the repository. The model is loaded from Hugging Face at run time.

Datasets are hosted on Kaggle:

https://www.kaggle.com/datasets/ahmedamir7/codebert-satd-multiclass-datasets

The trained model is hosted on Hugging Face:

https://huggingface.co/ahmedamirahmed/codebert-satd-multiclass

---

## End-to-End Workflow

```text
cppsatd.csv
    ↓
Cleaning and label standardization
    ↓
Stratified train/validation/test split
    ↓
Training-set class-weight calculation
    ↓
CodeBERT tokenization at 256 tokens
    ↓
Multiclass CodeBERT fine-tuning
    ↓
Best checkpoint selected using validation macro F1
    ↓
Six-class internal test evaluation
    ↓
Derived binary SATD evaluation
    ↓
Load independent comment.csv
    ↓
Hide satd and type columns from the model
    ↓
Batch inference using comment text only
    ↓
Binary and multiclass prediction outputs
    ↓
Error analysis and report generation
    ↓
Canonical SATD evidence JSON for TRACE
```

---

## Reproducing the Results

1. Download the dataset from Kaggle (see [Dataset Access](#dataset-access)).
2. The scripts load the published model from Hugging Face automatically (see [Using the Published Hugging Face Model](#using-the-published-hugging-face-model)). No manual download is needed.
3. Run `satd_batch.py` on `comment.csv`. Only the comment text is used as input (see [Batch Prediction](#batch-prediction-from-a-csv-file-satd_batchpy)).
4. Derive the binary SATD decision from the multiclass prediction.
5. Compare the results against the evaluation reports described in [Saved Files](#saved-files).

The fine-tuning configuration is documented in the sections above.

### Resources

**Dataset**

https://www.kaggle.com/datasets/ahmedamir7/codebert-satd-multiclass-datasets

**Model**

https://huggingface.co/ahmedamirahmed/codebert-satd-multiclass

---

## Acknowledgments

This project uses:

- Microsoft CodeBERT
- Hugging Face Transformers
- Hugging Face Datasets
- PyTorch
- scikit-learn
- pandas
- NumPy
- Matplotlib
- Seaborn