"""Internal HTTP entry point used by the backend to start an analysis."""
import logging
import sys
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, ValidationError

# The existing forecasting MVP is a top-level package in this model directory.
sys.path.insert(0, str(Path(__file__).resolve().parent / "prediction-models"))

from app.orchestration.orchestrator.graph import analysis_graph
from app.file_risk.api import register_fastapi_routes
from prediction.forecasting_mvp.api import register_fastapi_routes as register_forecast_routes


logger = logging.getLogger(__name__)
app = FastAPI(title="TRACE AI Service", docs_url=None, redoc_url=None)
register_fastapi_routes(app)
register_forecast_routes(app)


@app.exception_handler(RequestValidationError)
async def log_request_validation_error(request: Request, exc: RequestValidationError):
    # Validation inputs can contain repository identifiers and commit data; log only field paths and error codes.
    safe_errors = [{"loc": error.get("loc"), "type": error.get("type")} for error in exc.errors()]
    logger.warning("Request validation failed for %s: %s", request.url.path, safe_errors)
    return await request_validation_exception_handler(request, exc)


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
    """Run the connected LangGraph phases for one backend analysis request."""
    request = {
        "analysisId": trigger.analysisId,
        "repositoryId": trigger.repositoryId,
        "repository": trigger.repository,
        "branch": trigger.branch,
        "commitSha": trigger.commitSha,
    }
    try:
        result = analysis_graph.invoke({"trigger": request})
        logger.info("Analysis graph completed: id=%s status=%s", trigger.analysisId,
                    result.get("status"))
    except Exception:
        logger.exception("Data pipelines failed: id=%s", trigger.analysisId)


@app.post("/internal/analyses", status_code=202)
async def start_analysis(request: Request, background_tasks: BackgroundTasks):
    raw_body = await request.body()
    logger.info("Received internal analysis trigger (%s JSON bytes)", len(raw_body))
    try:
        trigger = AnalysisTrigger.model_validate_json(raw_body)
    except ValidationError as exc:
        safe_errors = [{"loc": error.get("loc"), "type": error.get("type")} for error in exc.errors()]
        logger.warning(
            "Invalid internal analysis trigger (%s received bytes, content-length=%s, transfer-encoding=%s): %s",
            len(raw_body), request.headers.get("content-length"),
            request.headers.get("transfer-encoding"), safe_errors,
        )
        raise HTTPException(status_code=422, detail="Invalid analysis trigger.") from exc

    background_tasks.add_task(_run_pipeline, trigger)
    return {"analysisId": trigger.analysisId, "status": "ACCEPTED"}
