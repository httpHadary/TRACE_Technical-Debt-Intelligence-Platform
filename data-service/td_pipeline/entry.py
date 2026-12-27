"""Entry point for the orchestrator / backend.

    from entry import run_analysis
    path = run_analysis("https://github.com/square/retrofit", "trunk")
    df = pandas.read_csv(path)            # mart_all_levels.csv: project + module + file rows, see "level"

Blocks until the whole run is finished (hours for big repos; one build + scan per week). Needs SONAR_TOKEN in the
environment and SonarQube running. The same URL + branch asked again returns the finished file at once.

Raises:  InvalidInput (bad URL/branch/setup, do not retry) | Busy (another run is going, retry later)
         | AnalysisFailed (build/scan/validation failed; .result has the details)
"""
import contextlib, io, json

import run_from_url


class AnalysisError(Exception):
    def __init__(self, message, result=None):
        super().__init__(message)
        self.result = result or {}


class InvalidInput(AnalysisError):
    pass


class Busy(AnalysisError):
    pass


class AnalysisFailed(AnalysisError):
    pass


def _result_from_output(text):
    """Read the final JSON result emitted by run_from_url, ignoring progress logs."""
    lines = text.splitlines()
    for start in range(len(lines) - 1, -1, -1):
        if not lines[start].lstrip().startswith("{"):
            continue
        try:
            result = json.loads("\n".join(lines[start:]))
        except json.JSONDecodeError:
            continue
        if isinstance(result, dict) and "status" in result:
            return result
    return {"message": text[-500:]}


def run_analysis(url, branch, weeks=150, end=None, since=None, *, limit=0, force=False, update=False, out_dir=None,
                 work=None, repo_marts=None, sonar=None, min_built_share=None, min_free_gb=15, origin_sha=None):
    """Run the pipeline on `branch` (one commit per week) and return the path of mart_all_levels.csv.

    weeks  number of weekly snapshots (default 150, like the paper; 0 = the whole history)
    end    last week 'YYYY-MM-DD' (default: today -> the 150 weeks before today)
    since  first week 'YYYY-MM-DD': then `weeks` weeks counted FORWARD from it and `end` is ignored
    A window never runs past the branch's last commit (later weeks would only repeat it)."""
    argv = [url, "--branch", branch]
    argv += ["--weeks", str(weeks)]
    if since:                      # since wins: the window starts there and `end` is not used
        argv += ["--since", str(since)]
    elif end:
        argv += ["--end", str(end)]
    if origin_sha:
        argv += ["--origin-sha", origin_sha]
    if limit:
        argv += ["--limit", str(limit)]
    if min_free_gb is not None:
        argv += ["--min-free-gb", str(min_free_gb)]
    if force:
        argv.append("--force")
    if update:
        argv.append("--update")
    for flag, val in (("--out-dir", out_dir), ("--work", work), ("--repo-marts", repo_marts),
                      ("--sonar", sonar), ("--min-built-share", min_built_share)):
        if val is not None:
            argv += [flag, str(val)]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = run_from_url.main(argv)
    text = buf.getvalue()
    res = _result_from_output(text)
    if code == 2:
        raise InvalidInput(res.get("message", "invalid input"), res)
    if code == 75:
        raise Busy(res.get("message", "busy"), res)
    if code != 0 or not res.get("mart_csv"):
        raise AnalysisFailed(f"{res.get('status', 'ERROR')}: {res.get('message', '')}", res)
    return res["mart_csv"]
