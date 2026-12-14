"""Connected offline MVP; no hidden collection or unfinished model stage."""
from copy import deepcopy
import json

from app.preprocessing import prepare
from app.satd.api import classify_comments
from app.orchestration.schemas.request import validate_request
from app.orchestration.repositories.analysis_repository import forecast_observations


def _satd(request, identity, predictor):
    detector = request.get('detector', 'codebert')
    if 'snapshot' not in request:
        output = classify_comments(request.get('comments', []), **identity, predictor=predictor,
                                   model_path=request.get('model_path'), detector=detector)
        output['model_version'] = request.get('model_version') if detector == 'codebert' else None
        return output
    from app.satd.satd_service import build_snapshot
    import modules
    spec = request['snapshot']
    if not isinstance(spec, dict) or set(spec) != {'repo_path', 'snapshot_time_utc', 'module_strategy'}:
        raise ValueError('Snapshot requires repo_path, snapshot_time_utc, module_strategy')
    decision = spec['module_strategy']
    from contracts import digest
    if (not isinstance(decision, dict) or decision.get('repository_id') != identity['repository_id']
            or decision.get('mapping_id') != digest({k: v for k, v in decision.items() if k != 'mapping_id'})):
        raise ValueError('Frozen module strategy identity or hash mismatch')
    import config
    if decision.get('scope') != list(config.EXTRA_PRODUCTION_ROOTS):
        raise ValueError('Source scope differs from frozen module strategy')
    mapper = modules.mapper_for_commit(spec['repo_path'], identity['commit_sha'], decision)
    # Extract rule candidates independently; neural classification uses the exact
    # extracted comments, not the working tree or rule-selected subset.
    snapshot = build_snapshot(spec['repo_path'], identity['commit_sha'], identity['repository_id'], mapper,
                              snapshot_time_utc=spec['snapshot_time_utc'])
    comments = [dict(text=c['comment_text'], file_path=c['file_path'], language='Java',
                     line_start=c['start_line'], line_end=c['end_line'], module_id=c['module_id'])
                for c in snapshot['comments']]
    output = classify_comments(comments, **identity, predictor=predictor,
                               model_path=request.get('model_path'), detector=detector)
    output['snapshot'] = snapshot
    output['model_version'] = request.get('model_version') if detector == 'codebert' else None
    if snapshot['snapshot_status'] == 'UNAVAILABLE':
        output['status'] = 'UNAVAILABLE'
        output['errors'].append(dict(code='EXTRACTION_UNAVAILABLE'))
    return output


def run_analysis(request, *, satd_predictor=None):
    """Run one versioned JSON request, reusing an explicitly injected predictor.

    Invalid top-level contracts raise ValueError. Component failures are typed
    output errors so independent evidence remains available. Inputs are read-only.
    """
    validate_request(request)
    request = deepcopy(request)
    identity = {k: request[k] for k in ('analysis_id', 'repository_id', 'commit_sha')}
    result = dict(version='trace.analysis.result.v1', **identity, errors=[])
    try:
        result['features'] = prepare(request['columns'], profile=request.get('profile'))
    except ValueError as exc:
        result['features'] = dict(status='INVALID', prediction_eligible=False,
                                  errors=[dict(code='INVALID_PROFILE_OR_COLUMNS', message=str(exc))])
    for error in result['features']['errors']:
        result['errors'].append(dict(stage='preprocessing', **error))
    if request.get('observations') is None:
        result['forecast'] = dict(status='NOT_CONFIGURED', model='persistence', forecasts=[], errors=[],
                                  reason='EXPLICIT_OBSERVATIONS_REQUIRED')
    else:
        try:
            result['forecast'] = forecast_observations(request['observations'], repository_id=request['repository_id'],
                                                       commit_sha=request['commit_sha'])
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            result['forecast'] = dict(status='UNAVAILABLE', model='persistence', forecasts=[],
                                      errors=[dict(code='INVALID_OBSERVATIONS', type=type(exc).__name__,
                                                   reason=str(exc) if isinstance(exc, ValueError) else 'MALFORMED_OBSERVATION_SOURCE')])
    if request.get('satd') is None:
        result['satd'] = dict(status='NOT_REQUESTED', evidence=[], errors=[])
    else:
        try:
            result['satd'] = _satd(request['satd'], {k: identity[k] for k in ('repository_id', 'commit_sha')}, satd_predictor)
        except Exception as exc:
            result['satd'] = dict(status='UNAVAILABLE', evidence=[],
                                  errors=[dict(code='SATD_STAGE_FAILED', type=type(exc).__name__)])
    for stage in ('forecast', 'satd'):
        result['errors'].extend(dict(stage=stage, **error) for error in result[stage]['errors'])
    result['architecture'] = dict(status='AVAILABLE' if request.get('architecture') is not None else 'NOT_CONFIGURED',
                                  measurements=request.get('architecture'), adjustment='NONE')
    result['summary'] = dict(forecast_model='persistence', risk_score=None, remediation_model='NOT_CONFIGURED',
                             accounting='STATIC_ANALYZER_MINUTES_SATD_AND_ARCHITECTURE_SEPARATE',
                             available_forecasts=sum(f['status'] == 'AVAILABLE' for f in result['forecast']['forecasts']),
                             satd_evidence_records=len(result['satd']['evidence']))
    result['status'] = 'PARTIAL' if result['errors'] or any(result[s]['status'] in
        ('INVALID', 'UNAVAILABLE', 'INCOMPLETE', 'NOT_CONFIGURED', 'PARTIAL') for s in ('features', 'forecast', 'satd')) else 'AVAILABLE'
    json.dumps(result, allow_nan=False)
    return result
