"""Evidence-bound file risk bundles for the read-only local explorer.

Ported from FadyYosry77/TechDebt360-MVP, revision
8806bfd35072c554d4e9b9a49ef40b46c00f1977, forecasting_mvp/file_risk.py.
Sonar measurements, Git activity and optional Tesoro warnings remain separate.
The original review-priority-v1 policy is not a calibrated risk prediction.
"""
from __future__ import annotations

import csv
from bisect import bisect_left
import hashlib
import json
import math
import os
import posixpath
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = "file-risk.v1"
HEURISTIC_VERSION = "review-priority-v1"
TESORO_CODEBERT = "NamCyan/codebert-base-technical-debt-code-tesoro"
TESORO_GRAPHCODEBERT = "NamCyan/graphcodebert-base-technical-debt-code-tesoro"
TESORO_LABEL_ORDER = ("DESIGN", "IMPLEMENTATION", "DEFECT", "TEST")
TESORO_LABEL_SOURCE = "https://github.com/NamCyan/tesoro#data-structure"
TESORO_MODEL_CARD_SOURCE = "https://huggingface.co/NamCyan/codebert-base-technical-debt-code-tesoro"
SUPPORTED_EXTENSIONS = {
    ".java": "Java", ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript",
}


class FileRiskError(ValueError):
    """Invalid or incomplete file-risk evidence."""


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_file_path(value):
    """Return a repository-relative POSIX path or reject traversal/absolute paths."""
    if not isinstance(value, str) or not value or "\x00" in value or "\\" in value:
        raise FileRiskError("Invalid repository file path")
    if value != value.strip() or value.startswith("/") or posixpath.normpath(value) != value or value == ".":
        raise FileRiskError("Repository file path must be relative and normalized")
    if value.startswith("../") or value == "..":
        raise FileRiskError("Repository file path escapes repository")
    return value


def language_for(path):
    return SUPPORTED_EXTENSIONS.get(Path(path).suffix.lower(), "Unknown")


def _number(value):
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _effort_minutes(value):
    if type(value) in (int, float):
        return _number(value)
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)min)?", value.strip())
    if not match or not any(match.groups()):
        return None
    return float((int(match.group(1) or 0) * 8 * 60) + (int(match.group(2) or 0) * 60) + int(match.group(3) or 0))


def _status(value, unsupported=False):
    if unsupported:
        return {"value": None, "status": "UNSUPPORTED", "reason": "SOURCE_UNSUPPORTED"}
    number = _number(value)
    if number is None:
        return {"value": None, "status": "MISSING", "reason": "SOURCE_MISSING"}
    return {"value": number, "status": "OBSERVED", "reason": None}


def _load_json(path):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def load_sonar_measures(path):
    """Load operator-supplied per-file measures; never allocate project totals."""
    if path is None:
        return {}
    path = Path(path)
    if path.suffix.lower() == ".json":
        raw = _load_json(path)
        rows = raw.get("measures", raw) if isinstance(raw, dict) else raw
    else:
        with path.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
    if not isinstance(rows, list):
        raise FileRiskError("Sonar measures must be a list or CSV table")
    result = {}
    metadata = {"file_path", "path", "component", "language", "source_revision", "revision",
                "repository_id", "analysis_id", "analyzer_domain", "measurement_provenance"}
    artifact_hash = _sha256(path)
    for row in rows:
        if not isinstance(row, dict):
            raise FileRiskError("Sonar measure row must be an object")
        path_value = safe_file_path(row.get("file_path", row.get("path", row.get("component"))))
        if path_value in result:
            raise FileRiskError("Duplicate Sonar file measure")
        metrics = {key: _status(value) for key, value in row.items() if key not in metadata}
        debt = metrics.get("sqale_index", metrics.get("maintainability_debt_minutes"))
        result[path_value] = {
            "language": row.get("language") or language_for(path_value),
            "maintainability_debt_minutes": debt or _status(None), "metrics": metrics,
            "source": {"kind": "SONAR_FILE_MEASURES", "artifact": path.name, "sha256": artifact_hash,
                       "source_revision": row.get("source_revision") or row.get("revision"),
                       "repository_id": row.get("repository_id"),
                       "analysis_id": row.get("analysis_id"), "analyzer_domain": row.get("analyzer_domain"),
                       "measurement_provenance": row.get("measurement_provenance")},
        }
    return result


def load_sonar_issues(path):
    if path is None:
        return {}
    raw = _load_json(path)
    rows = raw.get("issues", raw) if isinstance(raw, dict) else raw
    if not isinstance(rows, list):
        raise FileRiskError("Sonar issues must be a list")
    result = {}
    artifact_hash = _sha256(path)
    for issue in rows:
        if not isinstance(issue, dict):
            raise FileRiskError("Sonar issue row must be an object")
        path_value = safe_file_path(issue.get("file_path", issue.get("path", issue.get("component"))))
        result.setdefault(path_value, []).append({
            "rule": issue.get("rule", issue.get("ruleKey")), "severity": issue.get("severity"),
            "type": issue.get("type", issue.get("issueType")), "message": issue.get("message"),
            "line": issue.get("line"),
            "effort_minutes": _status(_effort_minutes(issue.get("effort", issue.get("effortMinutes")))),
            "provenance": {"kind": "SONAR_ISSUE", "artifact": Path(path).name, "sha256": artifact_hash,
                           "repository_id": issue.get("repository_id"),
                           "source_revision": issue.get("source_revision") or issue.get("revision")},
        })
    return result


def _git(repo, args, check=True):
    repo = Path(repo).resolve()
    result = subprocess.run(["git", "-c", f"safe.directory={repo}", "-C", str(repo), *args], text=True,
                            encoding="utf-8", errors="strict", capture_output=True, timeout=120)
    if check and result.returncode:
        raise FileRiskError(f"Git command failed: {' '.join(args)}: {result.stderr.strip()}")
    return result


def _revision(repo, revision):
    if not isinstance(revision, str) or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", revision):
        raise FileRiskError("Full Git revision required")
    value = _git(repo, ["rev-parse", "--verify", f"{revision}^{{commit}}"]).stdout.strip()
    if value != revision:
        raise FileRiskError("Full Git commit revision required")
    return value


def _files_at(repo, revision):
    output = _git(repo, ["ls-tree", "-r", "-z", revision]).stdout
    # Exclude symlinks and submodules: neither is a source file at this revision.
    files = []
    for record in output.split("\0"):
        if not record:
            continue
        metadata, path = record.split("\t", 1)
        if metadata.split()[0] in ("100644", "100755") and language_for(path) != "Unknown":
            files.append(safe_file_path(path))
    return files


def _commit_date(repo, revision):
    value = _git(repo, ["show", "-s", "--format=%cI", revision]).stdout.strip()
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.astimezone(timezone.utc), int(parsed.timestamp())


def git_activity(repo, path, cutoff_epoch, revision):
    """Selected-revision ancestors only, with an inclusive UTC upper bound.

    Rename history is intentionally not inferred. Shallow history and empty
    path history are missing evidence, not observed zero activity.
    """
    provenance = {"kind": "GIT_LOG", "path": path, "revision": revision,
                  "cutoff_epoch": cutoff_epoch}
    if _git(repo, ["rev-parse", "--is-shallow-repository"]).stdout.strip() == "true":
        return {"status": "MISSING", "reason": "SHALLOW_HISTORY", "provenance": provenance}
    result = _git(repo, ["--literal-pathspecs", "log", revision,
                         "--format=%x1e%H%x09%ct%x09%an", "--numstat", "--", path])
    commits = []
    for record in result.stdout.split("\x1e"):
        lines = record.splitlines()
        if not lines:
            continue
        fields = lines[0].split("\t", 2)
        if len(fields) != 3:
            continue
        current = {"revision": fields[0], "timestamp": int(fields[1]), "author": fields[2],
                   "added": 0, "removed": 0}
        if current["timestamp"] > cutoff_epoch:
            continue
        for line in lines[1:]:
            if "\t" not in line:
                continue
            added, removed, _ = line.split("\t", 2)
            if added.isdigit() and removed.isdigit():
                current["added"] += int(added)
                current["removed"] += int(removed)
        commits.append(current)
    if not commits:
        return {"status": "MISSING", "reason": "NO_HISTORY_AT_CUTOFF", "provenance": provenance}
    recent_30 = [c for c in commits if cutoff_epoch - 30 * 86400 <= c["timestamp"] <= cutoff_epoch]
    recent_90 = [c for c in commits if cutoff_epoch - 90 * 86400 <= c["timestamp"] <= cutoff_epoch]
    first = min(c["timestamp"] for c in commits)
    return {
        "status": "OBSERVED", "commits_30d": len(recent_30), "commits_90d": len(recent_90),
        "lines_added_90d": sum(c["added"] for c in recent_90),
        "lines_removed_90d": sum(c["removed"] for c in recent_90),
        "file_age_utc": datetime.fromtimestamp(first, timezone.utc).isoformat().replace("+00:00", "Z"),
        "recent_commits": [{k: c[k] for k in ("revision", "timestamp", "author", "added", "removed")} for c in recent_90[:20]],
        "rename_status": "PATH_ONLY_NOT_FOLLOWED", "provenance": provenance,
    }


def extract_java_methods(source, file_path):
    """Extract methods with the original optional Java AST parser."""
    if len(source.encode("utf-8")) > 2 * 1024 * 1024:
        raise FileRiskError("JAVA_SOURCE_LIMIT_EXCEEDED")
    try:
        import javalang
    except ImportError as exc:
        raise FileRiskError("Java method extraction requires optional javalang") from exc
    # javalang reports positions after Java's Unicode-escape preprocessing.
    # Raw source slicing cannot use those transformed offsets.
    if re.search(r"\\u+[0-9a-fA-F]{4}", source):
        raise FileRiskError("JAVA_UNICODE_ESCAPE_SPANS_UNAVAILABLE")
    try:
        tokens = list(javalang.tokenizer.tokenize(source))
        tree = javalang.parser.Parser(tokens).parse()
    except Exception as exc:
        raise FileRiskError(f"Java parse failed for {file_path}: {exc}") from exc
    offsets = [0]
    for line in source.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    positions = [token.position for token in tokens]
    methods = []
    for declaration in (javalang.tree.MethodDeclaration, javalang.tree.ConstructorDeclaration):
        for _, node in tree.filter(declaration):
            if not node.position:
                continue
            start_line, start_col = node.position
            index = bisect_left(positions, node.position)
            closing = _method_terminator(tokens, index, javalang.tokenizer.Separator)
            end_line, end_col = closing.position
            first = offsets[start_line - 1] + start_col - 1
            last = offsets[end_line - 1] + end_col
            identity = {"file": file_path, "line": start_line, "column": start_col, "name": node.name}
            methods.append({"method_id": _digest(identity), "name": node.name, "start_line": start_line,
                            "start_column": start_col, "end_line": end_line, "source": source[first:last]})
    return methods


def _method_terminator(tokens, start, separator_type):
    parentheses = braces = 0
    for index in range(start, len(tokens)):
        token = tokens[index]
        if not isinstance(token, separator_type):
            continue
        match token.value:
            case "(":
                parentheses += 1
            case ")":
                parentheses -= 1
            case "{" if not parentheses:
                braces += 1
            case "}" if braces and not parentheses:
                braces -= 1
                if braces == 0:
                    return token
            case ";" if not parentheses and braces == 0:
                return token
    raise FileRiskError("JAVA_METHOD_TERMINATOR_UNAVAILABLE")


def _ai_for_file(path, source, inference):
    if language_for(path) != "Java":
        return {"status": "UNSUPPORTED", "reason": "MODEL_SCOPE_JAVA_ONLY", "language_scope": ["Java"]}
    if inference is None:
        return {"status": "NOT_RUN", "reason": "OPTIONAL_MODEL_NOT_REQUESTED"}
    try:
        methods = extract_java_methods(source, path)
        predictions, failures = inference.predict(methods)
        labels = {}
        for prediction in predictions:
            for label, score in prediction["scores"].items():
                labels[label] = max(labels.get(label, 0.0), score)
        predicted = sorted({label for prediction in predictions for label in prediction["predicted_labels"]})
        status = "BLOCKED" if failures and not predictions else "PARTIAL" if failures else "OBSERVED" if predictions else "NOT_RUN"
        return {"status": status, "reason": "ALL_METHODS_FAILED" if failures and not predictions else "NO_JAVA_METHODS" if not methods else None,
                "methods": predictions, "failures": failures,
                "labels": predicted, "scores": labels, "provenance": inference.provenance(), "experimental": True}
    except FileRiskError as exc:
        return {"status": "BLOCKED", "reason": str(exc), "provenance": inference.provenance(), "experimental": True}


def _priority(sonar, git):
    debt = sonar["maintainability_debt_minutes"].get("value")
    commits = git.get("commits_90d") if git.get("status") == "OBSERVED" else None
    churn = (git.get("lines_added_90d", 0) + git.get("lines_removed_90d", 0)) if commits is not None else None
    if debt is None and commits is None:
        return {"level": "Unknown", "status": "INSUFFICIENT_EVIDENCE", "heuristic": HEURISTIC_VERSION,
                "reason": "No verified Sonar maintainability measure or Git activity is available."}
    if (debt is not None and debt >= 120) or (debt is not None and debt >= 30 and commits is not None and commits >= 10) or (churn is not None and churn >= 1000 and commits >= 15):
        level = "High"
    elif (debt is not None and debt >= 30) or (commits is not None and commits >= 5) or (churn is not None and churn >= 200):
        level = "Medium"
    else:
        level = "Low"
    reasons = []
    if debt is not None:
        reasons.append(f"{debt:g} verified SonarQube maintainability minutes")
    if commits is not None:
        reasons.append(f"{commits} Git changes in the last 90 days")
    if churn is not None:
        reasons.append(f"{churn} changed lines in the last 90 days")
    return {"level": level, "status": "EVIDENCE_SUFFICIENT", "heuristic": HEURISTIC_VERSION,
            "reason": "Priority is based only on " + ", ".join(reasons) + "."}


def _source_text(repo, revision, path):
    return _git(repo, ["show", f"{revision}:{path}"]).stdout


def _review_file(repo, revision, path):
    from . import actionable as source_review

    unsupported = dict(status="UNSUPPORTED", findings=[], acknowledgments=[])
    if Path(path).suffix not in source_review.EXTENSIONS:
        return unsupported
    object_name = f"{revision}:{path}"
    empty = dict(status="PARTIAL", findings=[], acknowledgments=[])
    try:
        if int(_git(repo, ["cat-file", "-s", object_name]).stdout) > source_review.LIMIT:
            return dict(empty, reason="SOURCE_LIMIT")
        raw = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", object_name], capture_output=True,
                             check=True, timeout=30).stdout
        record = source_review.analyze(path, raw.decode("utf-8"))
        return dict(record, source_sha256=hashlib.sha256(raw).hexdigest())
    except (FileRiskError, UnicodeError, OSError, subprocess.SubprocessError):
        return dict(empty, reason="SOURCE_UNAVAILABLE")


def _binding(source, repository_id, revision):
    if source.get("source_revision") != revision:
        return "SOURCE_REVISION_MISSING_OR_MISMATCH"
    if source.get("repository_id") != repository_id:
        return "SOURCE_REPOSITORY_MISSING_OR_MISMATCH"
    return None


def build_bundle(repo, revision, out, sonar_measures=None, sonar_issues=None,
                 model_id=None, model_revision=None, max_methods=200, experimental_ai=False,
                 local_model_path=None, repository_id=None, *, actionable=False):
    """Build a new immutable bundle; no scans, downloads or model fitting."""
    from .tesoro import TesoroInference
    from . import actionable as source_review
    repo = Path(repo).absolute()
    if not repo.is_dir() or repo.is_symlink():
        raise FileRiskError("Existing real Git repository required")
    revision = _revision(repo, revision)
    repository_id = repository_id or repo.name
    cutoff, cutoff_epoch = _commit_date(repo, revision)
    measures, issues = load_sonar_measures(sonar_measures), load_sonar_issues(sonar_issues)
    if (model_id or local_model_path) and not experimental_ai:
        raise FileRiskError("Tesoro inference requires explicit experimental_ai opt-in")
    if local_model_path and not model_id:
        raise FileRiskError("Local model assets require an explicit Tesoro model_id")
    inference = TesoroInference(model_id, model_revision, max_methods, local_path=local_model_path) if model_id and experimental_ai else None
    policy = source_review.POLICY if actionable else HEURISTIC_VERSION
    files = {}
    selected_files = set(_files_at(repo, revision))
    rejected_paths = sorted((set(measures) | set(issues)) - selected_files)
    for path in sorted(selected_files):
        language = language_for(path)
        sonar = measures.get(path, {"language": language, "maintainability_debt_minutes": _status(None), "metrics": {},
                                   "source": {"kind": "SONAR_FILE_MEASURES", "status": "MISSING"}})
        if path in measures:
            reason = _binding(sonar["source"], repository_id, revision)
            if reason:
                sonar = {**sonar, "maintainability_debt_minutes": {**_status(None), "reason": reason},
                         "metrics": {key: {**_status(None), "reason": reason} for key in sonar["metrics"]},
                         "source": {**sonar["source"], "status": "REJECTED", "reason": reason}}
            else:
                sonar["source"]["status"] = "MATCHED"
        accepted_issues, rejected_issues = [], []
        for issue in issues.get(path, []):
            reason = _binding(issue["provenance"], repository_id, revision)
            if reason:
                rejected_issues.append({"status": "REJECTED", "reason": reason, "provenance": issue["provenance"]})
            else:
                accepted_issues.append(issue)
        git = git_activity(repo, path, cutoff_epoch, revision)
        ai = {"status": "UNSUPPORTED", "reason": "MODEL_SCOPE_JAVA_ONLY", "experimental": True} if language != "Java" else {"status": "NOT_RUN", "reason": "EXPERIMENTAL_AI_NOT_ENABLED", "experimental": True}
        if inference and language == "Java":
            try:
                ai = _ai_for_file(path, _source_text(repo, revision, path), inference)
            except (FileRiskError, UnicodeError, OSError, subprocess.TimeoutExpired) as exc:
                ai = {"status": "BLOCKED", "reason": "OPTIONAL_AI_SOURCE_UNAVAILABLE:" + type(exc).__name__,
                      "provenance": inference.provenance(), "experimental": True}
        row = {"file_id": _digest({"repository": repository_id, "revision": revision, "path": path}),
               "repository_id": repository_id, "revision": revision, "path": path, "language": language,
               "sonar": {**sonar, "issues": accepted_issues, "rejected_issues": rejected_issues}, "git": git, "ai": ai}
        if actionable:
            evidence = _review_file(repo, revision, path)
            row["actionable"] = evidence
            row["priority"] = source_review.priority(evidence)
        else:
            row["priority"] = _priority(row["sonar"], git)
        row["evidence"] = {"status": "OBSERVED" if row["sonar"]["maintainability_debt_minutes"]["status"] == "OBSERVED" or git["status"] == "OBSERVED" else "INSUFFICIENT",
                           "cutoff_utc": cutoff.isoformat().replace("+00:00", "Z")}
        files[path] = row
    source = {"kind": "GIT_REVISION", "repository_id": repository_id, "revision": revision,
              "cutoff_utc": cutoff.isoformat().replace("+00:00", "Z"), "rejected_paths": rejected_paths,
              "sonar_measures": {"name": Path(sonar_measures).name, "sha256": _sha256(sonar_measures)} if sonar_measures else None,
              "sonar_issues": {"name": Path(sonar_issues).name, "sha256": _sha256(sonar_issues)} if sonar_issues else None}
    model = inference.provenance() if inference else {"status": "NOT_REQUESTED", "experimental": True,
              "language_scope": ["Java"], "warning": ("Tesoro is disabled. Review priority uses actionable source evidence." if actionable else
                          "Experimental Tesoro inference is disabled; priority uses SonarQube and Git only.")}
    payload = {"schema_version": SCHEMA_VERSION, "files": [files[key] for key in sorted(files)],
               "source": source, "model": model, "heuristic": policy}
    manifest = {"schema_version": SCHEMA_VERSION, "status": "COMPLETE", "bundle_id": _digest(payload),
                "file_count": len(files), "source": source, "model": model, "heuristic": policy,
                "artifacts": {"files.json": _digest(payload["files"]), "source.json": _digest(source)}}
    out = Path(out).absolute()
    if out.exists() or out.is_symlink():
        raise FileRiskError("Output bundle must be new")
    out.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".file-risk-", dir=out.parent))
    try:
        (temporary / "files.json").write_bytes(_canonical(payload["files"]) + b"\n")
        (temporary / "source.json").write_bytes(_canonical(source) + b"\n")
        (temporary / "manifest.json").write_bytes(_canonical(manifest) + b"\n")
        verify_bundle(temporary)
        os.rename(temporary, out)
    except BaseException:
        for child in temporary.iterdir():
            child.unlink()
        temporary.rmdir()
        raise
    return manifest


def verify_bundle(root):
    from . import actionable as source_review

    root = Path(root).absolute()
    if root.is_symlink() or not root.is_dir():
        raise FileRiskError("Real bundle directory required")
    names = {"manifest.json", "files.json", "source.json"}
    if {p.name for p in root.iterdir()} != names or any((root / n).is_symlink() or not (root / n).is_file() for n in names):
        raise FileRiskError("Exact regular bundle artifacts required")
    manifest, files, source = (_load_json(root / n) for n in ("manifest.json", "files.json", "source.json"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != SCHEMA_VERSION or manifest.get("status") != "COMPLETE":
        raise FileRiskError("Invalid file-risk manifest")
    if not isinstance(source, dict) or not isinstance(files, list) or any(not isinstance(r, dict) for r in files):
        raise FileRiskError("Invalid file-risk data")
    policy = manifest.get("heuristic")
    if manifest.get("source") != source or policy not in (HEURISTIC_VERSION, source_review.POLICY):
        raise FileRiskError("File-risk source/policy mismatch")
    if len({r.get("file_id") for r in files}) != len(files) or len({r.get("path") for r in files}) != len(files):
        raise FileRiskError("Invalid file-risk file identities")
    for row in files:
        path = safe_file_path(row.get("path"))
        expected_id = _digest({"repository": source["repository_id"], "revision": source["revision"], "path": path})
        if row.get("file_id") != expected_id or row.get("revision") != source["revision"] or row.get("repository_id") != source["repository_id"]:
            raise FileRiskError("File-risk selected identity mismatch")
        if policy == source_review.POLICY and row["actionable"]["status"] == "OBSERVED" and not re.fullmatch(
                r"[0-9a-f]{64}", row["actionable"].get("source_sha256", "")):
            raise FileRiskError("Source review blob hash missing")
        expected_priority = (source_review.priority(row["actionable"]) if policy == source_review.POLICY
                             else _priority(row["sonar"], row["git"]))
        if row.get("priority") != expected_priority:
            raise FileRiskError("File-risk priority policy mismatch")
        debt = row["sonar"]["maintainability_debt_minutes"]
        if debt.get("status") == "OBSERVED":
            if _number(debt.get("value")) is None or _binding(row["sonar"]["source"], source["repository_id"], source["revision"]):
                raise FileRiskError("Unbound Sonar evidence")
        elif debt.get("value") is not None:
            raise FileRiskError("Missing evidence must not have a value")
        if row["git"].get("status") == "OBSERVED":
            gp = row["git"].get("provenance", {})
            if gp.get("revision") != source["revision"] or gp.get("path") != path:
                raise FileRiskError("Unbound Git evidence")
            if any(type(row["git"].get(k)) is not int or row["git"][k] < 0 for k in
                   ("commits_30d", "commits_90d", "lines_added_90d", "lines_removed_90d")):
                raise FileRiskError("Invalid Git activity counts")
    if manifest.get("artifacts") != {"files.json": _digest(files), "source.json": _digest(source)}:
        raise FileRiskError("File-risk artifact hash mismatch")
    if manifest.get("file_count") != len(files) or manifest.get("bundle_id") != _digest({"schema_version": SCHEMA_VERSION, "files": files, "source": source, "model": manifest.get("model"), "heuristic": manifest.get("heuristic")}):
        raise FileRiskError("File-risk manifest identity mismatch")
    return {"manifest": manifest, "files": files, "source": source}
