"""JSON request validation, deliberately independent of API frameworks."""
import json
import re


def validate_request(request):
    if not isinstance(request, dict):
        raise ValueError('Request must be a JSON object')
    allowed = {'version', 'analysis_id', 'repository_id', 'commit_sha', 'columns', 'profile',
               'observations', 'satd', 'architecture'}
    if set(request) - allowed or request.get('version') != 'trace.analysis.v1':
        raise ValueError('Unsupported request version or fields')
    for key in ('analysis_id', 'repository_id'):
        if not isinstance(request.get(key), str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', request[key]):
            raise ValueError(f'Explicit {key} required')
    if not isinstance(request.get('commit_sha'), str) or not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', request['commit_sha']):
        raise ValueError('Full lowercase commit_sha required')
    if not isinstance(request.get('columns'), dict):
        raise ValueError('Explicit columns object required')
    if request.get('architecture') is not None and not isinstance(request['architecture'], dict):
        raise ValueError('Architecture must be a separate measurements object')
    if 'profile' in request and request['profile'] is None:
        raise ValueError('Explicit profile cannot be null')
    satd = request.get('satd')
    if satd is not None:
        if not isinstance(satd, dict) or set(satd) - {'detector', 'comments', 'snapshot', 'model_path', 'model_version'}:
            raise ValueError('Invalid SATD request')
        if satd.get('detector', 'codebert') not in ('codebert', 'rules'):
            raise ValueError('Explicit supported SATD detector required')
        if 'comments' in satd and 'snapshot' in satd:
            raise ValueError('Choose comments or snapshot, not both')
        if not {'comments', 'snapshot'} & set(satd):
            raise ValueError('Explicit SATD comments or snapshot required')
        if not isinstance(satd.get('comments', []), list):
            raise ValueError('SATD comments must be an array')
        if 'model_version' in satd and (not isinstance(satd['model_version'], str) or not satd['model_version'].strip()):
            raise ValueError('Explicit model_version must be a nonempty string')
    try:
        json.dumps(request, allow_nan=False)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('JSON-compatible finite request required') from exc
    return request
