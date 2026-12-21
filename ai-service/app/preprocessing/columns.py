"""Deterministic JSON column preparation; no fitting, imputation or labels."""
from copy import deepcopy
from hashlib import sha256
import json
import math
import re


def _hash(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                             ensure_ascii=False, allow_nan=False).encode()).hexdigest()


DEFAULT_PROFILE = {
    'id': 'trace-mvp-origin', 'version': '1',
    'columns': [
        {'name': 'ncloc', 'aliases': ['ncloc_t0'], 'nonnegative': True},
        {'name': 'complexity', 'aliases': ['complexity_t0'], 'nonnegative': True},
        {'name': 'cognitive_complexity', 'aliases': ['cognitive_complexity_t0'], 'nonnegative': True},
        {'name': 'maintainability_minutes', 'aliases': ['sqale_index', 'sqale_index_t0'], 'nonnegative': True},
        {'name': 'reliability_minutes', 'aliases': ['bug_remediation_effort_t0'], 'nonnegative': True},
        {'name': 'security_minutes', 'aliases': ['vulnerability_remediation_effort_t0'], 'nonnegative': True},
        {'name': 'commits', 'aliases': ['commits_t0'], 'nonnegative': True},
        {'name': 'churn', 'aliases': ['churn_t0'], 'nonnegative': True},
    ],
}


def _past_only(name):
    # Explicitly reject label families from the weekly mart and future clocks.
    return (isinstance(name, str) and bool(re.fullmatch(r'[a-z][a-z0-9_]*', name))
            and not re.search(r'(^|_)(?:target|label|future|actual|prediction|endpoint|tplus)(_|\d|$)', name)
            and not re.search(r'(^|_)td_?\d', name)
            and not re.fullmatch(r'(?:sqale|(?:bug|vulnerability|code_smell)_remediation_effort)_(?:3w|1m|3m)(?:_.*)?', name)
            and not re.search(r'_t[1-9]\d*$', name))


def validate_profile(profile):
    if not isinstance(profile, dict) or set(profile) != {'id', 'version', 'columns'}:
        raise ValueError('Profile requires exactly id, version and columns')
    if any(not isinstance(profile[k], str) or not profile[k].strip() for k in ('id', 'version')):
        raise ValueError('Profile id and version required')
    if not isinstance(profile['columns'], list) or not profile['columns']:
        raise ValueError('Ordered nonempty profile columns required')
    seen = set()
    for col in profile['columns']:
        if not isinstance(col, dict) or set(col) != {'name', 'aliases', 'nonnegative'}:
            raise ValueError('Column requires name, aliases, nonnegative')
        if not isinstance(col['aliases'], list) or type(col['nonnegative']) is not bool:
            raise ValueError('Invalid column policy')
        for name in [col['name'], *col['aliases']]:
            if not _past_only(name) or name in seen:
                raise ValueError('Ambiguous or non-past-only profile column')
            seen.add(name)
    return profile


def _number(value, nonnegative):
    if value is None or isinstance(value, str) and not value.strip():
        return None
    if type(value) not in (str, int, float):
        raise ValueError('Numeric JSON measurement required')
    try:
        number = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError('Finite measurement required') from exc
    if not math.isfinite(number) or nonnegative and number < 0:
        raise ValueError('Finite nonnegative measurement required' if nonnegative else 'Finite measurement required')
    return number


def prepare(row, *, profile=None):
    """Map only allowlisted origin columns. Missing/invalid values stay null.

    Unknown columns (including future labels) are excluded and named in the
    audit, never hashed or returned with their possibly private contents.
    """
    profile = deepcopy(DEFAULT_PROFILE if profile is None else profile)
    validate_profile(profile)
    if not isinstance(row, dict) or any(not isinstance(k, str) for k in row):
        raise ValueError('JSON object with string column names required')
    features, errors, mappings, missing, used = {}, [], {}, [], set()
    for col in profile['columns']:
        name = col['name']
        present = [key for key in [name, *col['aliases']] if key in row]
        used.update(present)
        mappings[name] = present
        try:
            values = [_number(row[key], col['nonnegative']) for key in present]
            if len(set(values)) > 1:
                raise ValueError('Conflicting aliases')
            value = values[0] if values else None
        except ValueError as exc:
            value = None
            errors.append(dict(code='INVALID_COLUMN', column=name, message=str(exc)))
        features[name] = value
        if value is None:
            missing.append(name)
    result = dict(version='trace.features.v1', profile_id=profile['id'], profile_version=profile['version'],
                  profile_sha256=_hash(profile), columns=list(features), features=features,
                  values=list(features.values()), missing=missing, errors=errors,
                  status='INVALID' if errors else 'INCOMPLETE' if missing else 'AVAILABLE',
                  prediction_eligible=not errors and not missing,
                  audit=dict(mappings=mappings, excluded_columns=sorted(set(row) - used), imputation='NONE'))
    result['features_sha256'] = _hash(dict(profile_sha256=result['profile_sha256'], features=features))
    return result


def prepare_batch(rows, *, profile=None):
    if not isinstance(rows, list):
        raise ValueError('JSON row array required')
    validate_profile(DEFAULT_PROFILE if profile is None else profile)
    return [prepare(row, profile=profile) for row in rows]
