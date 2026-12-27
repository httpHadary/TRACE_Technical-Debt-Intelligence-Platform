"""Single-model routing policy for the fresh E2 benchmark contract.

The route uses only origin-known repository identity and requested horizon.
It never computes the non-selected neural alternative.
"""
from __future__ import annotations

from dataclasses import dataclass
import logging
import math
from typing import Any


ROUTING_POLICY_ID = 'java-websocket-h3-h4-chronos-quality-activity-v1'
CHRONOS_VARIANT = 'chronos_quality_activity'
HORIZON_INDEX = {3: 0, 4: 1, 12: 2}
logger = logging.getLogger(__name__)


def _finite_number(value: Any, *, nonnegative: bool = False) -> float:
    if isinstance(value, bool):
        raise ValueError('Finite numeric measurement required')
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError('Finite numeric measurement required') from exc
    if not math.isfinite(number) or nonnegative and number < 0:
        raise ValueError('Finite nonnegative measurement required' if nonnegative
                         else 'Finite numeric measurement required')
    return number


def choose_method(repository_id: str, horizon_revision_steps: int) -> str:
    """Choose a method using information available before the target exists."""
    normalized = repository_id.lower().replace('_', '-')
    if normalized == 'java-websocket' and horizon_revision_steps in (3, 4):
        return CHRONOS_VARIANT
    return 'persistence'


@dataclass(frozen=True)
class RoutedForecast:
    method: str
    prediction: float
    raw_prediction: float
    signed_delta: float
    status: str
    policy_id: str = ROUTING_POLICY_ID
    fallback_reason: str | None = None
    selected_method: str = 'persistence'
    interval_lower: float | None = None
    interval_upper: float | None = None


def _persistence_fallback(current: float, reason: str) -> RoutedForecast:
    return RoutedForecast('persistence', current, current, 0.0,
                          'ROUTER_PERSISTENCE_FALLBACK', fallback_reason=reason,
                          selected_method=CHRONOS_VARIANT)


def forecast_one(request: dict[str, Any], horizon_revision_steps: int, chronos_adapter: Any = None,
                 chronos_forecast_fn: Any = None) -> RoutedForecast:
    """Return one forecast without evaluating the unselected alternative.

    ``chronos_adapter`` must expose the existing principal adapter's ``predict``
    method. Persistence is constant-time and does not require model loading.
    If the selected Chronos adapter is unavailable, the call fails, or its
    output is invalid, persistence is used as a typed safety fallback.
    Persistence is never called as a comparison calculation.
    """
    return forecast_origin(request, (horizon_revision_steps,), chronos_adapter, chronos_forecast_fn)[horizon_revision_steps]


def forecast_origin(request: dict[str, Any], horizons: tuple[int, ...], chronos_adapter: Any = None,
                    chronos_forecast_fn: Any = None) -> dict[int, RoutedForecast]:
    """Forecast several horizons while invoking Chronos at most once."""
    if not horizons or any(h not in HORIZON_INDEX for h in horizons):
        raise ValueError('Unregistered measured-revision horizon')
    values = request.get('past_values')
    if not isinstance(values, list) or not values:
        raise ValueError('Origin-known past_values are required')
    current = _finite_number(values[-1], nonnegative=True)
    selected = {h: choose_method(request['repository_id'], h) for h in horizons}
    result = {h: RoutedForecast('persistence', current, current, 0.0, 'BASELINE')
              for h, method in selected.items() if method == 'persistence'}
    neural_horizons = [h for h, method in selected.items() if method != 'persistence']
    if not neural_horizons:
        return result
    if chronos_adapter is None:
        result.update(dict.fromkeys(neural_horizons, _persistence_fallback(current, 'CHRONOS_ADAPTER_UNAVAILABLE')))
        return result
    try:
        if chronos_forecast_fn is None:
            from td360_chronos2_principal.model import forecast as chronos_forecast_fn
        outputs, _ = chronos_forecast_fn(chronos_adapter, request, CHRONOS_VARIANT)
    except Exception:
        logger.exception('Selected Chronos inference failed')
        result.update(dict.fromkeys(neural_horizons, _persistence_fallback(current, 'CHRONOS_INFERENCE_FAILED')))
        return result
    try:
        by_horizon = {output['horizon_revision_steps']: output for output in outputs}
        if len(by_horizon) != len(outputs):
            raise ValueError('Duplicate Chronos forecast horizon')
        forecasts = {}
        for horizon in neural_horizons:
            output = by_horizon[horizon]
            if output['status'] == 'PERSISTENCE_FALLBACK':
                forecasts[horizon] = _persistence_fallback(current, 'CHRONOS_QUANTILE_CROSSING')
                continue
            if output['status'] != 'SUCCESS':
                raise ValueError('Unknown Chronos result status')
            prediction = _finite_number(output['prediction'], nonnegative=True)
            lower, upper = output.get('q10'), output.get('q90')
            if lower is not None or upper is not None:
                lower = _finite_number(lower, nonnegative=True)
                upper = _finite_number(upper, nonnegative=True)
                if not lower <= prediction <= upper:
                    raise ValueError('Invalid Chronos prediction interval')
            forecasts[horizon] = RoutedForecast(
                CHRONOS_VARIANT, prediction, _finite_number(output['raw_prediction']),
                _finite_number(output['signed_delta']), 'SUCCESS', selected_method=CHRONOS_VARIANT,
                interval_lower=lower, interval_upper=upper,
            )
        result.update(forecasts)
    except (KeyError, TypeError, ValueError):
        logger.exception('Selected Chronos output failed validation')
        result.update(dict.fromkeys(neural_horizons, _persistence_fallback(current, 'CHRONOS_INVALID_OUTPUT')))
    return result
