"""Public entry point: run the scan, convert the result, return the CSV path."""

import logging
import os
import re
import tempfile
from pathlib import Path

from .runner import DEFAULT_TIMEOUT_SECONDS, PipelineError, clone_and_scan
from .transformer import transform_cc_json_to_csv

logger = logging.getLogger(__name__)


def _sanitize_name(value: str) -> str:
    """Make one path component safe on Linux, macOS and Windows."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value.strip())
    # Trailing dots are invalid on Windows; this also neutralises "." and "..".
    return cleaned.rstrip(". ") or "default"


def _extract_repo_name(repo_url: str) -> str:
    """Repository name from an HTTPS, SSH, file:// URL or a local path."""
    last_part = re.split(r"[/\\:]", repo_url.strip().rstrip("/\\"))[-1]
    # Remove only a ".git" suffix, so "socket.io" and "next.js" stay intact.
    return _sanitize_name(last_part.removesuffix(".git"))


def run_codecharta_pipeline(
    repo_url: str,
    branch: str,
    base_results_dir: str | Path = "results",
    *,
    include_tests: bool = False,
    commit_sha: str | None = None,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
) -> str:
    """
    Scan one branch of a Git repository and return the path of the dependency CSV.

    Args:
        repo_url: Git clone URL (HTTPS or SSH) or local repository path.
        branch: Branch (or tag) to analyse.
        commit_sha: Optional full SHA to pin the scan to the backend-selected commit.
        base_results_dir: Root output folder. A relative path is resolved
            against the current working directory.
        include_tests: Also analyse test files (CodeCharta skips them by default).
        timeout_seconds: Time limit for each of the clone and the scan.

    Returns:
        Absolute path of <base_results_dir>/<repo_name>/<branch>/dependencies.csv.
        A branch such as "feature/x" becomes the nested folders feature/x.

    Raises:
        ValueError: repo_url or branch is empty.
        PipelineError: a tool is missing, or the clone, scan or conversion failed.
            Results from an earlier successful run are left untouched.
    """
    repo_url, branch = repo_url.strip(), branch.strip()
    if not repo_url or not branch:
        raise ValueError("repo_url and branch must be non-empty strings.")

    branch_parts = [_sanitize_name(part) for part in branch.split("/") if part]
    output_dir = Path(base_results_dir).resolve().joinpath(
        _extract_repo_name(repo_url), *branch_parts
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    json_path = output_dir / "dependencies.cc.json"
    csv_path = output_dir / "dependencies.csv"

    # Build both files in a staging folder and publish them only on success, so
    # a failed run can never leave a half-written or mismatched result behind.
    with tempfile.TemporaryDirectory(prefix=".staging_", dir=output_dir) as staging:
        staged_json = Path(staging) / json_path.name
        staged_csv = Path(staging) / csv_path.name

        clone_and_scan(
            repo_url,
            branch,
            staged_json,
            include_tests=include_tests,
            commit_sha=commit_sha,
            timeout_seconds=timeout_seconds,
        )
        try:
            transform_cc_json_to_csv(staged_json, staged_csv)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise PipelineError(f"Could not convert CodeCharta output: {exc}") from exc

        os.replace(staged_json, json_path)
        os.replace(staged_csv, csv_path)

    logger.info("Dependency CSV written to %s", csv_path)
    return str(csv_path)
