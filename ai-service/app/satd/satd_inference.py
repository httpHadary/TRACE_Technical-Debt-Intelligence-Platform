"""
Classify a source-code comment with the multiclass CodeBERT SATD model.

The script returns one JSON object per comment using the canonical
TRACE SATD evidence schema.

By default the model is loaded from Hugging Face:

    ahmedamirahmed/codebert-satd-multiclass
    (subfolder: codebert_cppsatd_multiclass)

It is downloaded on the first run and cached on your computer, so later
runs do not download it again. Use --model-path to load a local model
folder instead.

Examples
--------
Run the built-in example:

    python satd_inference.py

Classify one comment:

    python satd_inference.py \
        --comment "TODO: Remove this dependency cycle"

Include repository metadata:

    python satd_inference.py \
        --comment "TODO: Remove this dependency cycle" \
        --repository-id "shop-backend" \
        --commit-sha "full-git-commit-sha" \
        --file-path "src/orders/OrderService.java" \
        --language "Java" \
        --line-start 142 \
        --line-end 143

Use a local model folder instead of Hugging Face:

    python satd_inference.py \
        --model-path "D:\\path\\to\\model"

Pin an exact Hugging Face revision (commit hash) for reproducibility:

    python satd_inference.py --revision COMMIT_HASH
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Optional



# Published model on Hugging Face. The model files are stored in a
# subfolder of the repository, not at its root.
DEFAULT_MODEL_ID = "ahmedamirahmed/codebert-satd-multiclass"
DEFAULT_MODEL_SUBFOLDER = "codebert_cppsatd_multiclass"

DEFAULT_MAX_LENGTH = 256

DEFAULT_COMMENT = (
    "TODO: Implement password reset,. requirement"
)


def normalize_subfolder(subfolder: Optional[str]) -> str:
    """
    Return the Hugging Face subfolder, or "" for the repository root.

    "root", "." and "none" mean the files are at the repository root.
    (Passing an empty string on the command line is unreliable in
    PowerShell, so a word is accepted instead.)
    """

    value = (subfolder or "").strip().strip("/")

    if value.lower() in {"root", ".", "none"}:
        return ""

    return value


def check_remote_model_files(
    model_id: str,
    subfolder: str,
    revision: Optional[str],
) -> None:
    """
    Fail early with a clear message when config.json is not at the
    requested Hugging Face location.

    Without this check, a wrong subfolder produces confusing errors from
    inside the transformers library. If the check itself cannot run
    (offline, private repository without login, API error), it is
    skipped and the normal loading code decides what to do.
    """

    try:
        from huggingface_hub import HfApi

        api = HfApi()
        subfolder = normalize_subfolder(subfolder)
        config_path = (
            f"{subfolder}/config.json" if subfolder else "config.json"
        )
        exists = api.file_exists(
            model_id,
            config_path,
            revision=revision,
        )
    except Exception:
        return

    if exists:
        return

    try:
        top_level = sorted(
            name
            for name in api.list_repo_files(model_id, revision=revision)
            if "/" not in name
        )
    except Exception:
        top_level = []

    location = f"{model_id}/{subfolder}" if subfolder else model_id

    raise FileNotFoundError(
        f"config.json was not found at '{location}' on Hugging Face.\n"
        f"Files at the repository root: {top_level}\n"
        "If the model files are in a subfolder, pass "
        "--hf-subfolder FOLDER_NAME. If they are at the repository "
        "root, pass --hf-subfolder root."
    )


def add_model_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the model-source arguments shared by the SATD scripts."""

    parser.add_argument(
        "--model-path",
        type=Path,
        default=None,
        help=(
            "Local model folder. If omitted, the model is loaded from "
            "Hugging Face."
        ),
    )

    parser.add_argument(
        "--hf-model-id",
        type=str,
        default=DEFAULT_MODEL_ID,
        help=f"Hugging Face repository. Default: {DEFAULT_MODEL_ID}",
    )

    parser.add_argument(
        "--hf-subfolder",
        type=str,
        default=DEFAULT_MODEL_SUBFOLDER,
        help=(
            "Subfolder of the Hugging Face repository that holds the "
            "model files. Use 'root' if the files are at the repository "
            f"root. Default: {DEFAULT_MODEL_SUBFOLDER!r}"
        ),
    )

    parser.add_argument(
        "--revision",
        type=str,
        default=None,
        help=(
            "Optional Hugging Face revision (branch, tag or commit hash) "
            "to pin the exact model version."
        ),
    )


def describe_model_source(
    model_path: Optional[Path],
    model_id: str,
    subfolder: str,
    revision: Optional[str],
) -> str:
    """Return a readable description of where the model is loaded from."""

    if model_path is not None:
        return str(model_path)

    subfolder = normalize_subfolder(subfolder)
    location = f"{model_id}/{subfolder}" if subfolder else model_id
    suffix = f"@{revision}" if revision else ""

    return f"huggingface:{location}{suffix}"


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Classify a source-code comment with the multiclass CodeBERT "
            "SATD model and output a TRACE-compatible JSON object."
        )
    )

    add_model_arguments(parser)

    parser.add_argument(
        "--comment",
        type=str,
        default=DEFAULT_COMMENT,
        help="Source-code comment to classify.",
    )

    parser.add_argument(
        "--satd-id",
        type=str,
        default=None,
        help=(
            "Existing SATD record ID. If omitted, a stable test ID "
            "is generated from the comment and available metadata."
        ),
    )

    parser.add_argument(
        "--repository-id",
        type=str,
        default=None,
        help="Repository identifier supplied by the future scanner.",
    )

    parser.add_argument(
        "--commit-sha",
        type=str,
        default=None,
        help="Full Git commit SHA supplied by the future scanner.",
    )

    parser.add_argument(
        "--file-path",
        type=str,
        default=None,
        help="Source file path supplied by the future scanner.",
    )

    parser.add_argument(
        "--language",
        type=str,
        default=None,
        help="Programming language supplied by the future scanner.",
    )

    parser.add_argument(
        "--line-start",
        type=int,
        default=None,
        help="First source line occupied by the comment.",
    )

    parser.add_argument(
        "--line-end",
        type=int,
        default=None,
        help="Last source line occupied by the comment.",
    )

    parser.add_argument(
        "--max-length",
        type=int,
        default=DEFAULT_MAX_LENGTH,
        help=(
            "Maximum CodeBERT sequence length. "
            f"Default: {DEFAULT_MAX_LENGTH}"
        ),
    )

    parser.add_argument(
        "--remediation-minutes",
        type=int,
        default=None,
        help=(
            "Optional reviewed remediation estimate. "
            "The model does not generate this field."
        ),
    )

    return parser.parse_args()


def validate_model_directory(
    model_path: Path,
) -> None:
    """Verify that the folder contains a loadable local model."""

    if not model_path.exists():
        raise FileNotFoundError(
            "Model directory was not found:\n"
            f"{model_path.resolve()}\n\n"
            "Check the --model-path value, or omit it to load the "
            "model from Hugging Face."
        )

    if not model_path.is_dir():
        raise NotADirectoryError(
            "The model path is not a directory:\n"
            f"{model_path.resolve()}"
        )

    required_files = [
        "config.json",
        "tokenizer_config.json",
    ]

    missing_files = [
        filename
        for filename in required_files
        if not (model_path / filename).exists()
    ]

    has_model_weights = any(
        (model_path / filename).exists()
        for filename in (
            "model.safetensors",
            "pytorch_model.bin",
        )
    )

    if missing_files:
        raise FileNotFoundError(
            "The model directory is missing:\n"
            + "\n".join(
                f"- {filename}"
                for filename in missing_files
            )
        )

    if not has_model_weights:
        raise FileNotFoundError(
            "No model weights were found. Expected one of:\n"
            "- model.safetensors\n"
            "- pytorch_model.bin"
        )


def normalize_label(label: str) -> str:
    """Normalize a configured model label for reliable comparison."""

    return (
        str(label)
        .strip()
        .upper()
        .replace("_", " ")
        .replace("-", " ")
    )


def find_non_satd_id(
    id2label: dict[int, str],
) -> int:
    """Find the output ID corresponding to NON-SATD."""

    accepted_names = {
        "NON SATD",
        "NONSATD",
        "NO SATD",
    }

    matches = [
        class_id
        for class_id, label in id2label.items()
        if normalize_label(label) in accepted_names
    ]

    if len(matches) != 1:
        raise ValueError(
            "Expected exactly one NON-SATD class, but found "
            f"{len(matches)}.\n"
            f"Model mapping: {id2label}"
        )

    return matches[0]


def map_category(model_label: str) -> Optional[str]:
    """
    Convert the model's multiclass label into the public API category.

    NON-SATD has no SATD category, so it returns None.
    """

    normalized = normalize_label(model_label)

    category_mapping = {
        "DESIGN/CODE DEBT": "DESIGN",
        "DESIGN CODE DEBT": "DESIGN",
        "DESIGN/CODE": "DESIGN",
        "DESIGN CODE": "DESIGN",
        "CODE DEBT": "DESIGN",
        "DESIGN DEBT": "DESIGN",

        "REQUIREMENT DEBT": "REQUIREMENT",
        "REQUIREMENT": "REQUIREMENT",

        "DEFECT DEBT": "DEFECT",
        "DEFECT": "DEFECT",
        "BUG DEBT": "DEFECT",

        "TEST DEBT": "TEST",
        "TEST": "TEST",
        "TESTING DEBT": "TEST",

        "DOCUMENTATION DEBT": "DOCUMENTATION",
        "DOCUMENTATION": "DOCUMENTATION",
        "DOCUMENT DEBT": "DOCUMENTATION",
    }

    return category_mapping.get(normalized)


def create_satd_id(
    comment: str,
    repository_id: Optional[str],
    commit_sha: Optional[str],
    file_path: Optional[str],
    line_start: Optional[int],
) -> str:
    """
    Generate a stable temporary SATD identifier.

    This is suitable for testing. In the final system, the persistence
    layer may replace it with a database-generated identifier.
    """

    identity_parts = [
        repository_id or "",
        commit_sha or "",
        file_path or "",
        str(line_start) if line_start is not None else "",
        comment,
    ]

    identity_text = "|".join(identity_parts)

    short_hash = hashlib.sha256(
        identity_text.encode("utf-8")
    ).hexdigest()[:12]

    return f"satd-{short_hash}"


class SATDPredictor:
    """
    Load the model once and classify source-code comments.

    If model_path is given, the model is loaded from that local folder
    (no network access). Otherwise it is loaded from Hugging Face, using
    model_id and subfolder. The first Hugging Face load downloads and
    caches the files.
    """

    def __init__(
        self,
        model_path: Optional[Path] = None,
        max_length: int = 256,
        model_id: str = DEFAULT_MODEL_ID,
        subfolder: str = DEFAULT_MODEL_SUBFOLDER,
        revision: Optional[str] = None,
    ) -> None:
        # Keep schema helpers and explicit-input orchestration usable without
        # installing neural dependencies. Loading remains explicit.
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.max_length = max_length

        if model_path is not None:
            model_path = Path(model_path)
            validate_model_directory(model_path)

            source = str(model_path.resolve())
            load_options: dict[str, Any] = {"local_files_only": True}
        else:
            source = model_id
            load_options = {"subfolder": normalize_subfolder(subfolder)}

            if revision:
                load_options["revision"] = revision

            check_remote_model_files(
                model_id=model_id,
                subfolder=subfolder,
                revision=revision,
            )

        self.model_source = describe_model_source(
            model_path=model_path,
            model_id=model_id,
            subfolder=subfolder,
            revision=revision,
        )

        self.device = torch.device(
            "cuda"
            if torch.cuda.is_available()
            else "cpu"
        )

        try:
            self.tokenizer = AutoTokenizer.from_pretrained(
                source,
                **load_options,
            )

            self.model = (
                AutoModelForSequenceClassification
                .from_pretrained(
                    source,
                    **load_options,
                )
                .to(self.device)
            )
        except Exception as error:
            if model_path is not None:
                raise

            raise OSError(
                "Could not load the model from Hugging Face "
                f"({self.model_source}). Check the internet connection, "
                "the repository name and the subfolder, or use "
                "--model-path with a local model folder.\n"
                f"Original error: {type(error).__name__}: {error}"
            ) from error

        self.model.eval()

        self.id2label = {
            int(class_id): str(label)
            for class_id, label
            in self.model.config.id2label.items()
        }

        self.non_satd_id = find_non_satd_id(
            self.id2label
        )

    def classify(
        self,
        comment: str,
    ) -> dict[str, Any]:
        """Return raw model classification information."""

        import torch

        comment = str(comment).strip()

        if not comment:
            raise ValueError(
                "The comment cannot be empty."
            )

        encoded_comment = self.tokenizer(
            comment,
            return_tensors="pt",
            truncation=True,
            max_length=self.max_length,
            padding=True,
        )

        encoded_comment = {
            key: value.to(self.device)
            for key, value in encoded_comment.items()
        }

        with torch.inference_mode():
            logits = self.model(
                **encoded_comment
            ).logits

            probabilities = torch.softmax(
                logits,
                dim=-1,
            )[0]

        predicted_id = int(
            probabilities.argmax().item()
        )

        predicted_model_label = self.id2label[
            predicted_id
        ]

        predicted_score = float(
            probabilities[predicted_id].item()
        )

        is_satd = (
            predicted_id != self.non_satd_id
        )

        return {
            "predicted_id": predicted_id,
            "model_label": predicted_model_label,
            "is_satd": is_satd,
            "category": (
                map_category(predicted_model_label)
                if is_satd
                else None
            ),
            "score": predicted_score,
        }


def build_output_record(
    predictor: SATDPredictor,
    comment: str,
    satd_id: Optional[str] = None,
    repository_id: Optional[str] = None,
    commit_sha: Optional[str] = None,
    file_path: Optional[str] = None,
    language: Optional[str] = None,
    line_start: Optional[int] = None,
    line_end: Optional[int] = None,
    remediation_minutes: Optional[int] = None,
) -> dict[str, Any]:
    """
    Build the final TRACE-compatible SATD detection record.

    Fields unavailable to the model remain null until repository
    mining, source parsing, explanation, review, or estimation
    components provide them.
    """

    comment = str(comment).strip()

    classification = predictor.classify(
        comment
    )

    if satd_id is None:
        satd_id = create_satd_id(
            comment=comment,
            repository_id=repository_id,
            commit_sha=commit_sha,
            file_path=file_path,
            line_start=line_start,
        )

    public_label = (
        "SATD"
        if classification["is_satd"]
        else "NON_SATD"
    )

    return {
        "satd_id": satd_id,
        "repository_id": repository_id,
        "commit_sha": commit_sha,
        "file_path": file_path,
        "language": language,
        "line_start": line_start,
        "line_end": line_end,
        "comment": comment,

        "classification": {
            "label": public_label,
            "category": classification["category"],
            "score": round(
                classification["score"],
                6,
            ),
            "score_type": (
                "uncalibrated_model_score"
            ),
        },

        "evidence": {
            # The classifier does not produce a faithful natural-language
            # explanation. Leave this null instead of inventing one.
            "explanation": None,
            "source": "SOURCE_COMMENT",
        },

        "review_status": (
            "DETECTED_UNVERIFIED"
            if classification["is_satd"]
            else "NOT_DETECTED_UNVERIFIED"
        ),

        # This requires later estimation or human review.
        "remediation_minutes": remediation_minutes,
    }


def main() -> int:
    args = parse_arguments()

    try:
        predictor = SATDPredictor(
            model_path=args.model_path,
            max_length=args.max_length,
            model_id=args.hf_model_id,
            subfolder=args.hf_subfolder,
            revision=args.revision,
        )

        output_record = build_output_record(
            predictor=predictor,
            comment=args.comment,
            satd_id=args.satd_id,
            repository_id=args.repository_id,
            commit_sha=args.commit_sha,
            file_path=args.file_path,
            language=args.language,
            line_start=args.line_start,
            line_end=args.line_end,
            remediation_minutes=(
                args.remediation_minutes
            ),
        )

        # Standard output contains JSON only.
        # This allows another service to parse the script output directly.
        print(
            json.dumps(
                output_record,
                indent=2,
                ensure_ascii=False,
            )
        )

        return 0

    except Exception as error:
        # Errors go to stderr so stdout remains valid JSON on success.
        print(
            json.dumps(
                {
                    "error": {
                        "type": type(error).__name__,
                        "message": str(error),
                    }
                },
                indent=2,
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
