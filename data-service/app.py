"""Internal execution API for the TD mart and CodeCharta data pipelines."""

import logging
import json
import os
import re
from urllib.request import Request, urlopen
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from entry import AnalysisError, run_analysis
from trace_codecharta import PipelineError, run_codecharta_pipeline

logger = logging.getLogger(__name__)
app = FastAPI(title="TRACE Data Service", docs_url=None, redoc_url=None)
DATA_ROOT = Path(os.getenv("TRACE_DATA_ROOT", "/data"))


def _commit_date(repository: str, sha: str) -> str:
    request = Request(
        f"https://api.github.com/repos/{repository}/commits/{sha}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "TRACE-data-service"},
    )
    with urlopen(request, timeout=15) as response:
        payload = json.loads(response.read())
    return payload["commit"]["committer"]["date"][:10]


class PipelineRequest(BaseModel):
    analysisId: int = Field(gt=0)
    repositoryId: int = Field(gt=0)
    repository: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$")
    branch: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._/-]+$")
    commitSha: str = Field(pattern=r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")


@app.get("/health")
def health():
    return {"status": "UP"}


def _run_td_mart(request: PipelineRequest):
    run_root = DATA_ROOT / str(request.analysisId)
    work = run_root / "work"
    td_output = run_root / "td-mart"
    marts = run_root / "marts"
    for path in (work, td_output, marts):
        path.mkdir(parents=True, exist_ok=True)

    repo_url = f"https://github.com/{request.repository}.git"
    sonar_url = os.getenv("SONAR_URL", "http://sonarqube:9000")
    try:
        selected_commit_date = _commit_date(request.repository, request.commitSha)
        mart_path = run_analysis(
            repo_url,
            request.branch,
            weeks=int(os.getenv("TD_PIPELINE_WEEKS", "150")),
            end=selected_commit_date,
            origin_sha=request.commitSha.lower(),
            out_dir=str(td_output),
            work=str(work),
            repo_marts=str(marts),
            sonar=sonar_url,
            min_free_gb=float(os.getenv("TD_PIPELINE_MIN_FREE_GB", "15")),
        )
    except (AnalysisError, ValueError, OSError, KeyError) as exc:
        logger.exception("TD mart pipeline failed: analysis=%s", request.analysisId)
        raise HTTPException(status_code=502, detail={
            "analysisId": request.analysisId,
            "status": "FAILED",
            "stage": "DATA_GATHERING",
            "error": str(exc)[:1000],
        }) from exc

    return {"status": "COMPLETED", "csvPath": mart_path, "through": selected_commit_date,
            "originSha": request.commitSha.lower()}


def _run_codecharta(request: PipelineRequest):
    slug = re.sub(r"[^A-Za-z0-9_.-]", "_", request.repository)
    cc_output = DATA_ROOT / str(request.analysisId) / "codecharta"
    cc_output.mkdir(parents=True, exist_ok=True)
    repo_url = f"https://github.com/{request.repository}.git"
    try:
        csv_path = run_codecharta_pipeline(repo_url, request.branch, cc_output / slug,
                                          commit_sha=request.commitSha)
    except (PipelineError, ValueError, OSError) as exc:
        logger.exception("CodeCharta pipeline failed: analysis=%s", request.analysisId)
        raise HTTPException(status_code=502, detail={
            "analysisId": request.analysisId,
            "status": "FAILED",
            "stage": "DEPENDENCY_GRAPH_GENERATION",
            "error": str(exc)[:1000],
        }) from exc
    return {"status": "COMPLETED", "csvPath": csv_path}


@app.post("/internal/pipelines/td-mart")
def run_td_mart(request: PipelineRequest):
    return {"analysisId": request.analysisId, **_run_td_mart(request)}


@app.post("/internal/pipelines/codecharta")
def run_codecharta(request: PipelineRequest):
    return {"analysisId": request.analysisId, **_run_codecharta(request)}


@app.post("/internal/pipelines")
def run_pipelines(request: PipelineRequest):
    """Compatibility route; both outputs remain available to older callers."""
    mart = _run_td_mart(request)
    graph = _run_codecharta(request)
    return {"analysisId": request.analysisId, "repositoryId": request.repositoryId,
            "commitSha": request.commitSha.lower(), "status": "COMPLETED",
            "tdMart": mart, "dependencyGraph": graph}
