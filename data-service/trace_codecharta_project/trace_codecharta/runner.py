"""Clone a repository and run the CodeCharta dependency parser on it."""

import logging
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 1800


class PipelineError(RuntimeError):
    """The pipeline could not produce a result."""


def _find_tool(name: str) -> str:
    # shutil.which also finds Windows wrappers such as ccsh.cmd, which
    # subprocess would not find from the bare name.
    path = shutil.which(name)
    if path is None:
        raise PipelineError(f"'{name}' was not found on PATH. See the documentation.")
    return path


def _run(command: list[str], step: str, timeout_seconds: int) -> None:
    logger.info("Starting %s", step)
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    if step == "CodeCharta scan":
        # CodeCharta extracts native Tree-sitter libraries to Java's temp dir.
        # The general /tmp mount is noexec, so use the dedicated executable tmpfs.
        native_tmp = os.environ.get("CODECHARTA_NATIVE_TMP", "/tmp/codecharta-native")
        env["TMPDIR"] = native_tmp
        env["JAVA_TOOL_OPTIONS"] = (
            f"{env.get('JAVA_TOOL_OPTIONS', '')} -Djava.io.tmpdir={native_tmp}"
        ).strip()
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            stdin=subprocess.DEVNULL,
            # Fail instead of waiting for a username/password prompt.
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise PipelineError(f"{step} timed out after {timeout_seconds} s.") from exc

    if result.returncode != 0:
        details = f"{result.stdout}\n{result.stderr}".strip()[-2000:]
        raise PipelineError(
            f"{step} failed (exit code {result.returncode}):\n{details}"
        )


def clone_and_scan(
    repo_url: str,
    branch: str,
    output_json_path: Path,
    *,
    include_tests: bool = False,
    commit_sha: str | None = None,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
) -> Path:
    """
    Shallow-clone one branch into a temporary directory and write the
    uncompressed CodeCharta result to output_json_path.
    """
    git = _find_tool("git")
    ccsh = _find_tool("ccsh")
    output_json_path = Path(output_json_path).resolve()

    with tempfile.TemporaryDirectory(prefix="cc_repo_") as temp_dir:
        repo_dir = Path(temp_dir) / "repo"

        _run(
            [
                git,
                "-c", "core.longpaths=true",  # deep Java trees on Windows
                "clone",
                "--depth", "1",
                "--branch", branch,
                "--",  # a URL starting with "-" is never read as an option
                repo_url,
                str(repo_dir),
            ],
            "git clone",
            timeout_seconds,
        )

        if commit_sha is not None:
            if not re.fullmatch(r"[0-9a-fA-F]{40,64}", commit_sha):
                raise ValueError("commit_sha must be a full Git SHA.")
            # The selected commit may predate the shallow branch tip. Fetch it explicitly
            # and detach so the graph is tied to the revision validated by the backend.
            _run([git, "-C", str(repo_dir), "fetch", "--depth", "1", "origin", commit_sha],
                 "fetch selected commit", timeout_seconds)
            _run([git, "-C", str(repo_dir), "checkout", "--detach", "FETCH_HEAD"],
                 "checkout selected commit", timeout_seconds)

        scan_command = [
            ccsh,
            "dependencyparser",
            str(repo_dir),
            "-nc",  # not compressed
            "-o", str(output_json_path),
        ]
        if include_tests:
            scan_command.append("--include-tests")
        _run(scan_command, "CodeCharta scan", timeout_seconds)

    if not output_json_path.is_file():
        raise PipelineError(f"CodeCharta produced no output at {output_json_path}")
    return output_json_path
