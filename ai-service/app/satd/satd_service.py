"""Revision-bound Java SATD candidate extraction for the weekly module pipeline.

The rule engine is deliberately a transparent candidate detector, not a
probability estimator or a source of remediation effort. This module performs
no network, model-download, or repository-scan side effects on import.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
_PREDICTION_MODELS = _REPO_ROOT / "ai-service" / "app" / "prediction-models"
for _path in (_PREDICTION_MODELS, _REPO_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import config
import modules
from contracts import digest, read_json, safe_id, source_path, write_json

SCHEMA_VERSION = "satd-snapshot-v1"
DETECTOR_VERSION = "java-comment-rules-v1"
EXTRACTOR_VERSION = "java-tree-sitter-v1"
PARSER_VERSION = "tree-sitter-java-0.23.5"

# Rules are deliberately legible and return candidates only. They do not
# estimate severity, repayment, effort, or a calibrated probability.
RULES = (
    ("TODO", re.compile(r"\bTODO\b", re.IGNORECASE)),
    ("FIXME", re.compile(r"\bFIXME\b", re.IGNORECASE)),
    ("XXX", re.compile(r"\bXXX\b", re.IGNORECASE)),
    ("HACK", re.compile(r"\bHACK\b", re.IGNORECASE)),
    ("WORKAROUND", re.compile(r"\bWORKAROUND\b", re.IGNORECASE)),
    ("TEMPORARY", re.compile(r"\b(?:TEMPORARY|TEMP)\b", re.IGNORECASE)),
    ("DEBT_LANGUAGE", re.compile(r"\b(?:technical\s+debt|tech\s+debt)\b", re.IGNORECASE)),
    ("NOT_IMPLEMENTED", re.compile(r"\bnot\s+implemented\b", re.IGNORECASE)),
)


class SnapshotIdentityError(ValueError):
    """The requested source identity or its proof is inconsistent."""


class ExtractionUnavailable(Exception):
    """A source file could not be completely decoded for comment extraction."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class ModelAdapter:
    """Optional adapter interface; return bool/None labels, never scores.

    Implementations may be supplied explicitly to the CLI as ``module:factory``.
    The output is supplemental candidate evidence and is not included in the
    rule-derived weekly feature counts.
    """

    version = "unspecified"

    def annotate(self, comment):
        raise NotImplementedError


def _git(repo, *args, binary=False):
    repo = Path(repo).resolve()
    completed = subprocess.run(
        ["git", "-c", f"safe.directory={repo}", "-C", str(repo), *args],
        check=False,
        capture_output=True,
        text=not binary,
        encoding=None if binary else "utf-8",
        errors=None if binary else "strict",
    )
    if completed.returncode:
        raise SnapshotIdentityError(f"Git identity/read failed: {args[0]}")
    return completed.stdout


def _utc_timestamp(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise SnapshotIdentityError("Snapshot time must be an ISO-8601 UTC timestamp ending in Z")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise SnapshotIdentityError("Invalid snapshot time") from exc
    if parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise SnapshotIdentityError("Snapshot time must be UTC")
    return parsed.isoformat().replace("+00:00", "Z")


def _resolve_commit(repo, commit):
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", commit):
        raise SnapshotIdentityError("Commit must be a full Git object ID")
    resolved = _git(repo, "rev-parse", "--verify", f"{commit}^{{commit}}").strip().lower()
    if resolved != commit.lower():
        raise SnapshotIdentityError("Selected commit does not resolve to the exact requested object")
    return resolved


def _git_blob(repo, commit, path):
    path = source_path(path)
    entry = _git(repo, "ls-tree", "-z", commit, "--", f':(literal){path}', binary=True)
    records = [item for item in entry.split(b"\0") if item]
    if len(records) != 1:
        raise SnapshotIdentityError(f"Git tree entry missing or ambiguous: {path}")
    try:
        metadata, found_path = records[0].split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        found_path = found_path.decode("utf-8", "strict")
    except (ValueError, UnicodeDecodeError) as exc:
        raise SnapshotIdentityError(f"Malformed Git tree entry: {path}") from exc
    if found_path != path or kind != "blob" or mode not in {"100644", "100755"}:
        raise SnapshotIdentityError(f"Source file is not a regular Git blob: {path}")
    content = _git(repo, "cat-file", "blob", oid, binary=True)
    return oid, content


def extract_java_comments(source):
    """Return every Java comment using the pinned Tree-sitter grammar."""
    if not isinstance(source, str):
        raise ExtractionUnavailable("DECODE_ERROR")
    try:
        from tree_sitter import Language, Parser
        import tree_sitter_java
    except ImportError as exc:
        raise ExtractionUnavailable("TREE_SITTER_UNAVAILABLE") from exc
    # Tree-sitter reports rows consistently for LF input; normalize legacy
    # newline forms without changing the logical line numbers or comment text.
    source = source.replace('\r\n', '\n').replace('\r', '\n')
    source_bytes = source.encode("utf-8", "strict")
    parser = Parser(Language(tree_sitter_java.language()))
    tree = parser.parse(source_bytes)
    if tree.root_node.has_error:
        raise ExtractionUnavailable("TREE_SITTER_PARSE_ERROR")
    comments = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type in {"line_comment", "block_comment"}:
            comments.append({
                "start_line": node.start_point[0] + 1,
                "end_line": node.end_point[0] + 1,
                "text": source_bytes[node.start_byte:node.end_byte].decode("utf-8"),
            })
        stack.extend(reversed(node.children))
    return sorted(comments, key=lambda item: (item["start_line"], item["end_line"]))


def _classify_comment(repo_id, commit, path, module_id, comment, adapter=None):
    text = comment["text"]
    rule_ids = [name for name, pattern in RULES if pattern.search(text)]
    comment_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    comment_id = digest({"repository_id": repo_id, "commit_sha": commit, "file_path": path,
                         "start_line": comment["start_line"], "end_line": comment["end_line"],
                         "comment_sha256": comment_sha})
    model_candidate = None
    if adapter is not None:
        result = adapter.annotate({"comment_id": comment_id, "file_path": path,
                                   "start_line": comment["start_line"], "end_line": comment["end_line"],
                                   "text": text})
        if result is not None and type(result) is not bool:
            raise TypeError("ModelAdapter.annotate must return bool/None, not a score or probability")
        model_candidate = result
    abstained = adapter is not None and model_candidate is None
    # Neural abstention cannot erase independently matched rule evidence.
    satd = bool(rule_ids) or model_candidate is True
    label = "SATD" if satd else "ABSTAINED" if abstained else "NOT_SATD"
    candidate_id = digest({"comment_id": comment_id, "rule_ids": rule_ids,
                           "model_candidate": model_candidate})
    return {
        "candidate_id": candidate_id if satd else None,
        "comment_id": comment_id,
        "repository_id": repo_id,
        "commit_sha": commit,
        "file_path": path,
        "module_id": module_id,
        "start_line": comment["start_line"],
        "end_line": comment["end_line"],
        "comment_sha256": comment_sha,
        "comment_text": text,
        "satd_label": label,
        "classification_status": "CANDIDATE" if satd else "ABSTAINED" if abstained else "CLASSIFIED",
        "rule_ids": rule_ids,
        "model_candidate": model_candidate,
        "model_adapter_version": getattr(adapter, "version", "") if adapter else "",
    }


def _comment_candidate(repo_id, commit, path, module_id, comment, adapter=None):
    """Compatibility helper returning only SATD-labelled comment evidence."""
    result = _classify_comment(repo_id, commit, path, module_id, comment, adapter)
    return result if result["satd_label"] == "SATD" else None


def _load_adapter(spec):
    if not spec:
        return None
    if ":" not in spec:
        raise ValueError("Model adapter must use module:factory syntax")
    module_name, factory_name = spec.split(":", 1)
    adapter = getattr(importlib.import_module(module_name), factory_name)()
    if not callable(getattr(adapter, "annotate", None)):
        raise TypeError("Model adapter must implement annotate(comment) -> bool | None")
    return adapter


def build_snapshot(repo_path, commit, repository_id, mapper, expected_paths=None,
                   expected_inventory=None, snapshot_time_utc=None, adapter=None):
    """Extract one exact Git snapshot and return its versioned immutable record."""
    repo = Path(repo_path).resolve()
    if not repo.is_dir():
        raise SnapshotIdentityError("Repository path does not exist")
    repository_id = safe_id(repository_id)
    if adapter is not None and (not isinstance(getattr(adapter, 'version', None), str)
                                or not adapter.version or adapter.version == 'unspecified'):
        raise ValueError('A configured model adapter must declare its version')
    commit = _resolve_commit(repo, commit)
    tree_oid = _git(repo, "rev-parse", f"{commit}^{{tree}}").strip().lower()
    if not snapshot_time_utc:
        raise SnapshotIdentityError("An exact snapshot_time_utc is required")
    snapshot_time_utc = _utc_timestamp(snapshot_time_utc)
    commit_time = _git(repo, 'show', '-s', '--format=%cI', commit).strip()
    if datetime.fromisoformat(commit_time) > datetime.fromisoformat(snapshot_time_utc.replace('Z', '+00:00')):
        raise SnapshotIdentityError("Selected source commit is after the snapshot cutoff")
    inventory = sorted(path for path in modules.list_files(repo, commit)
                       if modules.is_production_file(path))
    if expected_paths is not None and inventory != sorted(source_path(path) for path in expected_paths):
        raise SnapshotIdentityError("SATD eligible-file inventory differs from the verified snapshot")
    expected = {}
    if expected_inventory is not None:
        for item in expected_inventory:
            path = source_path(item.get("path"))
            if path in expected or not re.fullmatch(r"[0-9a-f]{64}", str(item.get("sha256", ""))):
                raise SnapshotIdentityError("Malformed or duplicate verified source inventory")
            expected[path] = item["sha256"]
        if sorted(expected) != inventory:
            raise SnapshotIdentityError("SATD file inventory differs from verified source hashes")

    file_records, extracted_comments, failures = [], [], []
    module_ids = set()
    for path in inventory:
        module_id = mapper.module_of(path)
        module_ids.add(module_id)
        blob_oid, content = _git_blob(repo, commit, path)
        source_sha = hashlib.sha256(content).hexdigest()
        if expected and expected[path] != source_sha:
            raise SnapshotIdentityError(f"Source checksum differs from verified snapshot: {path}")
        record = {"file_path": path, "module_id": module_id, "git_blob_oid": blob_oid,
                  "source_sha256": source_sha, "extraction_status": "OBSERVED"}
        try:
            text = content.decode("utf-8", "strict")
            comments = extract_java_comments(text)
        except UnicodeDecodeError:
            comments = None
            record["extraction_status"] = "UNAVAILABLE"
            record["failure_code"] = "DECODE_ERROR"
        except ExtractionUnavailable as exc:
            comments = None
            record["extraction_status"] = "UNAVAILABLE"
            record["failure_code"] = exc.code
        if comments is None:
            failures.append({"file_path": path, "module_id": module_id,
                             "failure_code": record["failure_code"]})
        else:
            record["line_count"] = len(text.splitlines())
            extracted_comments.extend((path, module_id, comment) for comment in comments)
        file_records.append(record)

    status = "UNAVAILABLE" if failures else "OBSERVED"
    failed_modules = {failure["module_id"] for failure in failures}
    comments, candidates = [], []
    for path, module_id, comment in extracted_comments:
        classified = _classify_comment(repository_id, commit, path, module_id, comment, adapter)
        comments.append(classified)
        if classified["satd_label"] == "SATD":
            candidate = dict(classified)
            candidate.pop("satd_label", None)
            candidate["evidence_status"] = "CANDIDATE"
            candidates.append(candidate)

    module_aggregates = {}
    for module_id in sorted(module_ids):
        module_candidates = [c for c in candidates if c["module_id"] == module_id]
        module_comments = [c for c in comments if c["module_id"] == module_id]
        if module_id not in failed_modules:
            module_aggregates[module_id] = {
                "status": "OBSERVED",
                "comment_count": len(module_comments),
                "rule_candidate_count": sum(bool(c["rule_ids"]) for c in module_candidates),
                "rule_candidate_file_count": len({c["file_path"] for c in module_candidates if c["rule_ids"]}),
                "satd_count": len(module_candidates),
                "not_satd_count": sum(c["satd_label"] == "NOT_SATD" for c in module_comments),
                # Adapter abstention is independent of the combined candidate
                # label; it may overlap rule-derived SATD counts.
                "abstained_count": sum(adapter is not None and c["model_candidate"] is None
                                       for c in module_comments),
            }
        else:
            module_aggregates[module_id] = {
                "status": "UNAVAILABLE", "comment_count": None,
                "rule_candidate_count": None, "rule_candidate_file_count": None,
                "satd_count": None, "not_satd_count": None, "abstained_count": None,
            }

    adapter_version = getattr(adapter, "version", "") if adapter else ""
    payload = {
        "schema_version": SCHEMA_VERSION,
        "detector_version": DETECTOR_VERSION,
        "extractor_version": EXTRACTOR_VERSION,
        "parser_version": PARSER_VERSION,
        "provenance": {
            "source": "EXACT_GIT_BLOBS",
            "study_mode": "RETROSPECTIVE_SOURCE_SNAPSHOT",
            "historical_online_availability": "NOT_CLAIMED",
            "extracted_at_utc": datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
            "service_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        },
        "repository_id": repository_id,
        "commit_sha": commit,
        "source_tree_oid": tree_oid,
        "snapshot_time_utc": snapshot_time_utc,
        "snapshot_status": status,
        "adapter_status": "NOT_CONFIGURED" if adapter is None else "CONFIGURED",
        "adapter_version": adapter_version,
        "inventory_count": len(file_records),
        "file_records": file_records,
        "extraction_failures": failures,
        "comments": comments,
        "candidates": candidates,
        "module_aggregates": module_aggregates,
    }
    payload["snapshot_sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                   allow_nan=False).encode("utf-8")
    ).hexdigest()
    payload["snapshot_id"] = digest({"schema_version": SCHEMA_VERSION,
                                      "repository_id": repository_id, "commit_sha": commit,
                                      "snapshot_time_utc": snapshot_time_utc,
                                      "snapshot_sha256": payload["snapshot_sha256"]})
    return payload


def verify_snapshot_record(snapshot):
    """Check the content digest and deterministic snapshot identity."""
    if not isinstance(snapshot, dict) or snapshot.get("schema_version") != SCHEMA_VERSION:
        raise SnapshotIdentityError("Unsupported SATD snapshot schema")
    supplied_sha = snapshot.get("snapshot_sha256")
    supplied_id = snapshot.get("snapshot_id")
    payload = {key: value for key, value in snapshot.items()
               if key not in {"snapshot_sha256", "snapshot_id"}}
    actual_sha = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                   allow_nan=False).encode("utf-8")
    ).hexdigest()
    expected_id = digest({"schema_version": snapshot.get("schema_version"),
                          "repository_id": snapshot.get("repository_id"),
                          "commit_sha": snapshot.get("commit_sha"),
                          "snapshot_time_utc": snapshot.get("snapshot_time_utc"),
                          "snapshot_sha256": actual_sha})
    if supplied_sha != actual_sha or supplied_id != expected_id:
        raise SnapshotIdentityError("SATD snapshot content hash or identity mismatch")
    return True


def snapshot_to_jsonl_line(snapshot):
    return json.dumps(snapshot, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, help="Git repository containing the selected revision")
    parser.add_argument("--commit", required=True, help="Full selected Git commit object ID")
    parser.add_argument("--repository-id", required=True)
    parser.add_argument("--module-strategy", required=True, help="Frozen module_strategy.json")
    parser.add_argument("--snapshot-time-utc", required=True, help="Exact weekly cutoff in ISO-8601 UTC Z form")
    parser.add_argument("--expected-inventory", help="Optional verified source inventory JSON array")
    parser.add_argument("--adapter", help="Optional module:factory ModelAdapter plugin")
    parser.add_argument("--output", required=True, help="Write the snapshot JSON to this new output path")
    args = parser.parse_args(argv)
    decision = read_json(args.module_strategy)
    if (decision.get('repository_id') != args.repository_id
            or decision.get('mapping_id') != digest({key: value for key, value in decision.items()
                                                     if key != 'mapping_id'})):
        raise SnapshotIdentityError('Frozen module strategy identity or hash mismatch')
    if decision.get('scope') != list(config.EXTRA_PRODUCTION_ROOTS):
        raise SnapshotIdentityError('Configured source scope differs from the frozen module strategy')
    repo = Path(args.repo).resolve()
    mapper = modules.mapper_for_commit(repo, args.commit, decision)
    expected_inventory = read_json(args.expected_inventory) if args.expected_inventory else None
    snapshot = build_snapshot(repo, args.commit, args.repository_id, mapper,
                              expected_inventory=expected_inventory,
                              snapshot_time_utc=args.snapshot_time_utc,
                              adapter=_load_adapter(args.adapter))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Publish a fully-written file exclusively. A concurrent invocation must
    # never pass an exists() check and overwrite an existing evidence record.
    fd, temporary = tempfile.mkstemp(prefix='.' + output.name + '.', dir=output.parent)
    os.close(fd)
    try:
        write_json(temporary, snapshot)
        os.link(temporary, output)
    finally:
        os.unlink(temporary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
