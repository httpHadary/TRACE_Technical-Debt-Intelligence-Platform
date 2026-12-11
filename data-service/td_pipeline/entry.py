"""Entry point for the orchestrator / backend.

    from entry import run_analysis
    path = run_analysis("https://github.com/square/retrofit", "trunk")
    df = pandas.read_csv(path)            # mart_all_levels.csv: project + module + file rows, see "level"

Blocks until the whole run is finished (hours or days for big repos). Needs SONAR_TOKEN in the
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


def run_analysis(url, branch, *, since=None, limit=0, force=False, update=False, out_dir=None,
                 work=None, repo_marts=None, sonar=None, min_built_share=None):
    """Run the pipeline on every commit of `branch` and return the path of mart_all_levels.csv."""
    argv = [url, "--branch", branch]
    if since:
        argv += ["--since", since]
    if limit:
        argv += ["--limit", str(limit)]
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
    try:
        res = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        res = {"message": text[-500:]}
    if code == 2:
        raise InvalidInput(res.get("message", "invalid input"), res)
    if code == 75:
        raise Busy(res.get("message", "busy"), res)
    if code != 0 or not res.get("mart_csv"):
        raise AnalysisFailed(f"{res.get('status', 'ERROR')}: {res.get('message', '')}", res)
    return res["mart_csv"]
