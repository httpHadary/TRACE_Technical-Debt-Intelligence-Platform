"""Internal HTTP entry point used by the backend to start an analysis."""
import logging

from fastapi import BackgroundTasks, FastAPI
from pydantic import BaseModel, Field

from app.orchestration.orchestrator.runner import run_analysis

logger = logging.getLogger(__name__)
app = FastAPI(title="TRACE AI Service", docs_url=None, redoc_url=None)


@app.get("/health")
def health():
    return {"status": "UP"}


class AnalysisTrigger(BaseModel):
    analysisId: int = Field(gt=0)
    repositoryId: int = Field(gt=0)
    repository: str = Field(min_length=3)
    branch: str = Field(min_length=1)
    commitSha: str = Field(pattern=r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")


def _run_pipeline(trigger: AnalysisTrigger) -> None:
    """Run the currently available orchestration stages for this selected revision."""
    request = {
        "version": "trace.analysis.v1",
        "analysis_id": str(trigger.analysisId),
        "repository_id": str(trigger.repositoryId),
        "commit_sha": trigger.commitSha.lower(),
        # Measurements and optional evidence are populated by the collection stages
        # as those integrations are connected. Empty columns preserve missingness.
        "columns": {},
    }
    try:
        result = run_analysis(request)
        logger.info("Analysis pipeline completed: id=%s status=%s", trigger.analysisId, result["status"])
    except Exception:
        logger.exception("Analysis pipeline failed: id=%s", trigger.analysisId)


@app.post("/internal/analyses", status_code=202)
def start_analysis(trigger: AnalysisTrigger, background_tasks: BackgroundTasks):
    background_tasks.add_task(_run_pipeline, trigger)
    return {"analysisId": trigger.analysisId, "status": "ACCEPTED"}
