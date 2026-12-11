"""Convert CodeCharta .cc.json dependency output into a file-to-file CSV."""

import csv
import json
import logging
from collections import Counter
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

FIELDNAMES = [
    "source_file",
    "target_file",
    "dependency_types",
    "declaration_dependency_count",
    "source_distinct_fan_out",
    "target_distinct_fan_in",
    "source_declarations",
    "target_declarations",
    "source_kinds",
    "target_kinds",
    "is_cyclic_cc",
    "is_pointing_upwards",
]

# CSV columns that hold sets of names, written pipe-delimited.
_SET_COLUMNS = (
    "dependency_types",
    "source_declarations",
    "target_declarations",
    "source_kinds",
    "target_kinds",
)


def _build_file_id_map(files: list[dict[str, Any]]) -> dict[str, str]:
    """Map each file node ID to its repository-relative path."""
    # CodeCharta wraps everything in one "root" folder. Unwrap only that one:
    # a real folder called "root" deeper in the repository must be kept.
    if len(files) == 1 and files[0].get("name") == "root":
        files = files[0].get("children", [])

    id_to_path: dict[str, str] = {}
    stack = [(node, "") for node in files]
    while stack:
        node, parent = stack.pop()
        path = f"{parent}/{node['name']}" if parent else node["name"]
        if node.get("type") == "File":
            id_to_path[node["id"]] = path
        else:
            stack.extend((child, path) for child in node.get("children", []))
    return id_to_path


def _aggregate(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Group declaration-level edges into one row per (source, target) file."""
    try:
        files = data["files"]
        lens = data["lenses"]["dependency"]
    except (KeyError, TypeError) as exc:
        # Do not turn a changed or wrong schema into a valid-looking empty CSV.
        raise ValueError("input has no 'files' / 'lenses.dependency' section") from exc

    id_to_path = _build_file_id_map(files)
    leaves = lens.get("leaves", {})
    rows: dict[tuple[str, str], dict[str, Any]] = {}
    unresolved = 0

    for edge in lens.get("leafEdges", []):
        from_id, to_id = edge.get("fromId"), edge.get("toId")
        if from_id not in id_to_path or to_id not in id_to_path:
            unresolved += 1
            continue
        if from_id == to_id:  # same-file reference
            continue

        row = rows.get((from_id, to_id))
        if row is None:
            row = rows[from_id, to_id] = {
                "source_file": id_to_path[from_id],
                "target_file": id_to_path[to_id],
                "declaration_dependency_count": 0,
                "is_cyclic_cc": False,
                "is_pointing_upwards": False,
                **{column: set() for column in _SET_COLUMNS},
            }

        row["declaration_dependency_count"] += edge.get("attributes", {}).get(
            "dependencies", 1
        )
        row["dependency_types"].update(edge.get("usage", []))
        row["is_cyclic_cc"] |= bool(edge.get("isCyclic"))
        row["is_pointing_upwards"] |= bool(edge.get("isPointingUpwards"))

        for side, file_id, leaf_key in (
            ("source", from_id, "fromLeaf"),
            ("target", to_id, "toLeaf"),
        ):
            name = edge.get(leaf_key)
            if name:
                row[f"{side}_declarations"].add(name)
                kind = leaves.get(file_id, {}).get(name, {}).get("kind")
                if kind:
                    row[f"{side}_kinds"].add(kind)

    if unresolved:
        logger.warning("Skipped %d edges pointing to unknown file IDs", unresolved)

    fan_out = Counter(source for source, _ in rows)
    fan_in = Counter(target for _, target in rows)

    for (from_id, to_id), row in rows.items():
        row["source_distinct_fan_out"] = fan_out[from_id]
        row["target_distinct_fan_in"] = fan_in[to_id]
        for column in _SET_COLUMNS:
            row[column] = "|".join(sorted(row[column]))
        row["dependency_types"] = row["dependency_types"] or "unknown"

    return sorted(rows.values(), key=lambda r: (r["source_file"], r["target_file"]))


def transform_cc_json_to_csv(input_json_path: Path, output_csv_path: Path) -> Path:
    """Read a .cc.json file and write the normalised dependency CSV."""
    with open(input_json_path, encoding="utf-8") as f:
        rows = _aggregate(json.load(f))

    if not rows:
        logger.warning("No cross-file dependencies found; writing a header-only CSV")

    with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    return Path(output_csv_path)
