"""
Classify every comment in comment.csv with the CodeBERT SATD model and
write the results to one JSON file.

Run from the same folder as satd_inference.py:

    python satd_batch.py

By default the model is loaded from Hugging Face
(ahmedamirahmed/codebert-satd-multiclass, subfolder
codebert_cppsatd_multiclass). It is downloaded on the first run and
cached, so later runs do not download it again.

The input CSV and the output JSON default to the current folder (see the
CONFIG block below). Override anything from the command line:

    python satd_batch.py --limit 500
    python satd_batch.py --input other.csv --output other.json
    python satd_batch.py --model-path "D:\\path\\to\\model"
    python satd_batch.py --revision COMMIT_HASH

Output JSON structure
---------------------
{
  "generated_at": "...",
  "input_file": "...",
  "model_path": "...",
  "results": [
    {
      "row_index": 0,
      "evidence": { ...canonical TRACE SATD evidence record, unchanged... },
      "reference": { "satd": "...", "type": "..." },
      "error": null
    },
    ...
  ],
  "summary": { "rows": ..., "satd": ..., "non_satd": ..., ... }
}

- "evidence" is exactly the canonical record from satd_inference.py.
- "reference" holds the other CSV columns (for comment.csv: satd, type).
  They are copied for evaluation only and are NEVER given to the model.
- Rows that cannot be classified have "evidence": null and an "error".
- Records are streamed to disk one by one, so large files do not need to
  fit in memory.
"""

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

if __package__ in (None, ''):
    # Preserve the documented direct-script invocation as well as module use.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.satd.satd_inference import (
    SATDPredictor,
    add_model_arguments,
    build_output_record,
    describe_model_source,
)


# ----------------------------------------------------------------------
# CONFIG - defaults. By default the current folder is used. Change
# BASE_DIRECTORY, or override the paths with command-line arguments.
# ----------------------------------------------------------------------
BASE_DIRECTORY = Path(".")

DEFAULT_INPUT_CSV = BASE_DIRECTORY / "comment.csv"

DEFAULT_OUTPUT_JSON = BASE_DIRECTORY / "comment_predictions.json"

DEFAULT_COMMENT_COLUMN = "comment"
DEFAULT_MAX_LENGTH = 256
PROGRESS_EVERY = 500

METADATA_TEXT_COLUMNS = ("repository_id", "commit_sha", "file_path", "language")
METADATA_INT_COLUMNS = ("line_start", "line_end")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Predict SATD for every comment in a CSV file "
        "and write the results as JSON."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_CSV)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_JSON)
    add_model_arguments(parser)
    parser.add_argument("--comment-column", default=DEFAULT_COMMENT_COLUMN)
    parser.add_argument("--max-length", type=int, default=DEFAULT_MAX_LENGTH)
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only process the first N rows (useful for a quick test).",
    )
    return parser.parse_args()


def clean_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def clean_int(value: Optional[str]) -> Optional[int]:
    value = clean_text(value)
    if value is None:
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def main() -> int:
    args = parse_arguments()

    if args.input.is_dir():
        print(
            f"The --input path is a folder, not a file: {args.input}\n"
            "Add the CSV file name to the path, for example: "
            f"{args.input / 'comment.csv'}",
            file=sys.stderr,
        )
        return 1

    if not args.input.exists():
        print(f"Input file not found: {args.input}", file=sys.stderr)
        return 1

    # Some comments are very long. The default csv limit is 128 KB.
    csv.field_size_limit(2**31 - 1)

    print(
        "Loading model from: "
        + describe_model_source(
            args.model_path,
            args.hf_model_id,
            args.hf_subfolder,
            args.revision,
        ),
        file=sys.stderr,
    )

    try:
        predictor = SATDPredictor(
            model_path=args.model_path,
            max_length=args.max_length,
            model_id=args.hf_model_id,
            subfolder=args.hf_subfolder,
            revision=args.revision,
        )
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)

    metadata_columns = set(METADATA_TEXT_COLUMNS) | set(METADATA_INT_COLUMNS)

    rows = 0
    satd_count = 0
    non_satd_count = 0
    failed = 0
    categories: Counter = Counter()
    interrupted = False

    with args.input.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)

        if reader.fieldnames is None:
            print("The CSV file has no header row.", file=sys.stderr)
            return 1

        if args.comment_column not in reader.fieldnames:
            print(
                f"Column '{args.comment_column}' not found.\n"
                f"Available columns: {reader.fieldnames}\n"
                "Use --comment-column to choose the right one.",
                file=sys.stderr,
            )
            return 1

        reference_columns = [
            name
            for name in reader.fieldnames
            if name != args.comment_column and name not in metadata_columns
        ]

        header = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "input_file": str(args.input),
            "model_path": predictor.model_source,
            "comment_column": args.comment_column,
            "reference_columns": reference_columns,
        }

        with args.output.open("w", encoding="utf-8") as target:
            # Write the opening of the JSON object, then stream the
            # results array one record per line.
            target.write(
                json.dumps(header, ensure_ascii=False)[:-1]
                + ', "results": [\n'
            )

            first_item = True

            try:
                for row_index, row in enumerate(reader):
                    if args.limit is not None and row_index >= args.limit:
                        break

                    rows += 1
                    comment = clean_text(row.get(args.comment_column))
                    reference = {
                        name: row.get(name) for name in reference_columns
                    }

                    evidence = None
                    error = None

                    if comment is None:
                        error = "empty comment"
                    else:
                        metadata = {
                            name: clean_text(row.get(name))
                            for name in METADATA_TEXT_COLUMNS
                        }
                        metadata.update(
                            {
                                name: clean_int(row.get(name))
                                for name in METADATA_INT_COLUMNS
                            }
                        )

                        try:
                            evidence = build_output_record(
                                predictor=predictor,
                                comment=comment,
                                **metadata,
                            )
                        except Exception as exc:
                            error = f"{type(exc).__name__}: {exc}"

                    if evidence is None:
                        failed += 1
                    elif evidence["classification"]["label"] == "SATD":
                        satd_count += 1
                        categories[
                            evidence["classification"]["category"]
                        ] += 1
                    else:
                        non_satd_count += 1

                    item = {
                        "row_index": row_index,
                        "evidence": evidence,
                        "reference": reference,
                        "error": error,
                    }

                    if not first_item:
                        target.write(",\n")
                    first_item = False
                    target.write(json.dumps(item, ensure_ascii=False))

                    if rows % PROGRESS_EVERY == 0:
                        print(f"Processed {rows} rows...", file=sys.stderr)

            except KeyboardInterrupt:
                interrupted = True
                print(
                    "\nInterrupted. Closing the JSON file with the rows "
                    "processed so far.",
                    file=sys.stderr,
                )

            finally:
                summary = {
                    "rows": rows,
                    "satd": satd_count,
                    "non_satd": non_satd_count,
                    "failed_or_skipped": failed,
                    "satd_by_category": dict(categories),
                    "complete": not interrupted,
                }
                target.write(
                    "\n], \"summary\": "
                    + json.dumps(summary, ensure_ascii=False)
                    + "}\n"
                )

    print(
        f"Done. Rows: {rows} | SATD: {satd_count} | "
        f"NON_SATD: {non_satd_count} | Failed or skipped: {failed}\n"
        f"Output: {args.output}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
