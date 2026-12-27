"""Versioned explicit-input orchestration boundary; four meanings, no blend."""
import json
import re
from app.file_risk.core import FileRiskError, verify_bundle
from .legacy_forecast import derive

VERSION = 'risk.handoff.v1'


def _unavailable(status, reason):
    return dict(status=status, reason=reason, results=[])


def run(request, *, removal_model=None, removal_provenance=None):
    """Return JSON-compatible, independently available results.

    request exact fields: version, repository_id, revision, file_risk_bundle,
    removal_inputs, forecast_source. Optional capabilities are explicit nulls.
    file_risk_bundle is an operator-supplied local bundle directory, not a DB key.
    """
    result = dict(version=VERSION, status='INVALID_INPUT', repository_id=None, revision=None,
                  priority=_unavailable('NOT_CONFIGURED', 'NO_FILE_RISK_BUNDLE'),
                  removal=_unavailable('NOT_CONFIGURED', 'NO_REMOVAL_INPUTS'),
                  forecast=_unavailable('NOT_CONFIGURED', 'NO_FORECAST_SOURCE'),
                  experimental_warnings=_unavailable('NOT_CONFIGURED', 'NO_FILE_RISK_BUNDLE'))
    try:
        json.dumps(request, allow_nan=False)
        fields = {'version', 'repository_id', 'revision', 'file_risk_bundle', 'removal_inputs', 'forecast_source'}
        if not isinstance(request, dict) or set(request) != fields or request['version'] != VERSION:
            raise ValueError('Exact risk.handoff.v1 fields required')
        if not isinstance(request['repository_id'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', request['repository_id']):
            raise ValueError('Repository identity required')
        if not isinstance(request['revision'], str) or not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', request['revision']):
            raise ValueError('Full lowercase selected revision required')
        if request['file_risk_bundle'] is not None and not isinstance(request['file_risk_bundle'], str):
            raise ValueError('Explicit bundle path or null required')
    except (ValueError, TypeError, OverflowError) as exc:
        return dict(result, reason=str(exc))
    result.update(status='COMPLETE', repository_id=request['repository_id'], revision=request['revision'])
    identity = {k: request[k] for k in ('repository_id', 'revision')}
    if request['file_risk_bundle'] is not None:
        try:
            bundle = verify_bundle(request['file_risk_bundle'])
            if any(bundle['source'].get(k) != v for k, v in identity.items()):
                raise FileRiskError('Selected repository/revision mismatch')
            result['priority'] = dict(status='AVAILABLE', policy=bundle['manifest']['heuristic'],
                bundle_id=bundle['manifest']['bundle_id'], results=[dict(path=r['path'], file_id=r['file_id'],
                priority=r['priority'], evidence=r['evidence']) for r in bundle['files']])
            warnings = [dict(path=r['path'], file_id=r['file_id'], warning=r['ai']) for r in bundle['files']]
            statuses = {r['ai']['status'] for r in bundle['files']}
            status = 'PARTIAL' if 'PARTIAL' in statuses or {'OBSERVED', 'BLOCKED'} <= statuses else 'AVAILABLE' if 'OBSERVED' in statuses else 'BLOCKED' if 'BLOCKED' in statuses else 'NOT_RUN'
            result['experimental_warnings'] = dict(status=status, results=warnings,
                                                   provenance=bundle['manifest']['model'])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            result['priority'] = _unavailable('UNAVAILABLE', type(exc).__name__)
            result['experimental_warnings'] = _unavailable('UNAVAILABLE', type(exc).__name__)
    if request['removal_inputs'] not in (None, []):
        try:
            from app.satd_removal import predict_batch
        except ModuleNotFoundError as exc:
            if exc.name != 'app.satd_removal':
                raise
            result['removal'] = _unavailable('UNAVAILABLE', 'SATD_REMOVAL_UNAVAILABLE')
        else:
            result['removal'] = predict_batch(request['removal_inputs'], removal_model, removal_provenance)
    if request['forecast_source'] is not None:
        try:
            _, forecasts = derive(request['forecast_source'])
            if not forecasts or any(f['repository_id'] != identity['repository_id'] or f['origin_revision'] != identity['revision'] for f in forecasts):
                raise ValueError('Forecast origin differs from selected repository/revision')
            result['forecast'] = dict(status='AVAILABLE' if all(f['status'] == 'AVAILABLE' for f in forecasts) else 'UNAVAILABLE',
                model='persistence', unit='analyzer_debt_minutes', current_accuracy='UNVALIDATED',
                source=request['forecast_source']['source'], results=forecasts)
        except (ValueError, TypeError, KeyError, ImportError, OSError) as exc:
            result['forecast'] = _unavailable('INVALID_INPUT' if isinstance(exc, (ValueError, TypeError, KeyError)) else 'UNAVAILABLE', type(exc).__name__)
    return result


__all__ = ['VERSION', 'run']
