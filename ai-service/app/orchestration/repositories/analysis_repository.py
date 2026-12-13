"""Adapter for already-collected observations. Never scans or queries a DB."""
from copy import deepcopy


def forecast_observations(source, *, repository_id, commit_sha):
    from app.prediction.forecasting_mvp.persistence_flow import TARGET, derive
    if not isinstance(source, dict):
        raise ValueError('Observation source must be a JSON object')
    history, forecasts = derive(deepcopy(source))
    if {row['repository_id'] for row in history} != {repository_id}:
        raise ValueError('Observation repository differs from request')
    if not forecasts or any(row['origin_revision'] != commit_sha for row in forecasts):
        raise ValueError('Latest observation revision differs from request')
    if any(row['target'] != TARGET for row in forecasts):
        raise ValueError(f'Integrated forecast requires target {TARGET}')
    return dict(status='AVAILABLE' if all(f['status'] == 'AVAILABLE' for f in forecasts) else 'UNAVAILABLE',
                model='persistence', current_accuracy='UNVALIDATED', history=history, forecasts=forecasts,
                errors=[])
