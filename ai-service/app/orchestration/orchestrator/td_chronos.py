"""Compute an opt-in Chronos shadow comparison without replacing served forecasts."""

import importlib
import logging
import os

import psycopg

from app.benchmarks.chronos_inputs import MAX_HISTORY, ChronosInputUnavailable, build_request, shadow_enabled
from app.benchmarks.router import CHRONOS_VARIANT, ROUTING_POLICY_ID, choose_method, forecast_origin
from app.orchestration.repositories.analysis_persistence import load_chronos_observations

logger = logging.getLogger(__name__)


def shadow_forecasts(trigger: dict, *, project_history: list[dict] | None = None) -> dict[int, dict]:
    repository = trigger["repository"]
    if not shadow_enabled(repository):
        return {}
    horizons = tuple(step for step in (3, 4, 12)
                     if choose_method(repository.rsplit("/", 1)[-1], step) == CHRONOS_VARIANT)
    common = {
        "mode": "SHADOW",
        "selected_model": CHRONOS_VARIANT,
        "routing_policy_id": ROUTING_POLICY_ID,
        "repository_id": trigger["repositoryId"],
        "branch": trigger["branch"],
        "origin_revision": trigger["commitSha"].lower(),
    }
    try:
        snapshot = load_chronos_observations(trigger["analysisId"])
        if snapshot is None:
            raise ChronosInputUnavailable("CHRONOS_INPUTS_NOT_PERSISTED")
        observations, available_at = snapshot
        request, missing = build_request(observations, repository, trigger["commitSha"])
        if project_history is not None:
            expected = project_history[-MAX_HISTORY:]
            if (request["history_shas"] != [row["revision"] for row in expected]
                    or request["past_values"] != [row["stock_minutes"] for row in expected]):
                raise ChronosInputUnavailable("CHRONOS_PROJECT_HISTORY_MISMATCH")
    except (ChronosInputUnavailable, psycopg.Error) as exc:
        if isinstance(exc, psycopg.Error):
            logger.exception("Could not read the Chronos shadow observations")
            reason = "CHRONOS_INPUT_STORE_UNAVAILABLE"
        else:
            reason = str(exc)
        return {
            step: {**common, "horizon_revision_steps": step, "status": "SKIPPED",
                   "actual_model": None, "fallback_reason": reason}
            for step in horizons
        }

    adapter = None
    forecast_fn = None
    try:
        factory = os.getenv("TD_CHRONOS_ADAPTER_FACTORY", "").strip()
        if factory:
            module_name, factory_name = factory.split(":", 1)
            adapter = getattr(importlib.import_module(module_name), factory_name)()
        else:
            from app.benchmarks.chronos_adapter import forecast, load_cpu

            adapter = load_cpu(os.getenv("TD_CHRONOS_MODEL_PATH", "/models/chronos"))
            forecast_fn = forecast
    except Exception:
        logger.exception("Could not initialize the Chronos shadow adapter")
    routed = forecast_origin(request, horizons, adapter, forecast_fn)
    return {
        step: {
            **common,
            "horizon_revision_steps": step,
            "status": row.status,
            "actual_model": row.method,
            "fallback_reason": row.fallback_reason,
            "selected_model_id": getattr(adapter, "model_id", None),
            "selected_model_revision": getattr(adapter, "model_revision", None),
            "source": "PROJECT_TD_MART",
            "context_id": request["context_id"],
            "history_revisions": request["history_shas"],
            "available_at": available_at.isoformat(),
            "missing_covariate_counts": missing,
            "persistence_reference_minutes": request["past_values"][-1],
            "prediction_minutes": row.prediction,
            "raw_prediction_minutes": row.raw_prediction,
            "predicted_change_minutes": row.signed_delta,
            "interval_lower": row.interval_lower,
            "interval_upper": row.interval_upper,
            "interval_status": "UNCALIBRATED" if row.interval_lower is not None else None,
        }
        for step, row in routed.items()
    }
