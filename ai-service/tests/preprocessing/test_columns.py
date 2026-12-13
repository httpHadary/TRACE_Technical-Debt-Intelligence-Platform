from copy import deepcopy
import json

import pytest
from app.preprocessing import DEFAULT_PROFILE, prepare, prepare_batch


def test_order_aliases_missingness_and_read_only_inputs():
    row = dict(ncloc_t0='12', complexity='3.5', TD_3w=999, label='private')
    original, profile = deepcopy(row), deepcopy(DEFAULT_PROFILE)
    result = prepare(row)
    assert row == original and DEFAULT_PROFILE == profile
    assert result['columns'] == [c['name'] for c in profile['columns']]
    assert result['values'][:2] == [12, 3.5]
    assert result['values'][2] is None
    assert result['status'] == 'INCOMPLETE' and not result['prediction_eligible']
    assert result['audit']['excluded_columns'] == ['TD_3w', 'label']
    assert 'private' not in json.dumps(result)
    assert prepare(dict(reversed(list(row.items())))) == result
    assert prepare_batch([row, row]) == [result, result]


@pytest.mark.parametrize('value', [-1, True, float('nan'), float('inf'), '-inf', 'not measured', 10**1000, [], {}])
def test_invalid_vectors_are_not_eligible(value):
    result = prepare(dict(ncloc=value))
    assert result['status'] == 'INVALID'
    assert result['features']['ncloc'] is None
    assert not result['prediction_eligible'] and result['errors']
    json.dumps(result, allow_nan=False)


def test_aliases_conflict_including_unknown_versus_measured():
    assert prepare(dict(ncloc='1', ncloc_t0=1))['errors'] == []
    for row in (dict(ncloc=1, ncloc_t0=2), dict(ncloc=None, ncloc_t0=1)):
        assert prepare(row)['errors'][0]['message'] == 'Conflicting aliases'


@pytest.mark.parametrize('name', ['TD_3w', 'td_3w', 'target', 'label', 'future_minutes', 'actual_minutes', 'ncloc_t1'])
def test_future_or_label_profile_mappings_rejected(name):
    profile = deepcopy(DEFAULT_PROFILE)
    profile['columns'][0]['aliases'] = [name]
    with pytest.raises(ValueError, match='past-only'):
        prepare({}, profile=profile)


@pytest.mark.parametrize('family', ['bug_remediation_effort', 'vulnerability_remediation_effort',
                                   'code_smell_remediation_effort', 'sqale'])
@pytest.mark.parametrize('horizon', ['3w', '1m', '3m'])
@pytest.mark.parametrize('suffix', ['', '_delta', '_status'])
@pytest.mark.parametrize('location', ['name', 'alias'])
def test_mart_future_target_families_rejected(family, horizon, suffix, location):
    target = f'{family}_{horizon}{suffix}'
    column = dict(name=target if location == 'name' else 'origin_measurement',
                  aliases=[target] if location == 'alias' else [], nonnegative=True)
    profile = dict(id='future-target', version='1', columns=[column])
    with pytest.raises(ValueError, match='past-only'):
        prepare({target: 1}, profile=profile)


def test_origin_effort_aliases_remain_allowed():
    result = prepare(dict(bug_remediation_effort_t0=2, vulnerability_remediation_effort_t0=3,
                          sqale_index_t0=4))
    assert result['errors'] == []
    assert result['features']['reliability_minutes'] == 2
    assert result['features']['security_minutes'] == 3
    assert result['features']['maintainability_minutes'] == 4


def test_custom_signed_profile_and_deterministic_hashes():
    profile = dict(id='signed-trend', version='1', columns=[dict(name='past_slope', aliases=[], nonnegative=False)])
    first = prepare(dict(past_slope=-2), profile=profile)
    assert first['status'] == 'AVAILABLE' and first['prediction_eligible']
    assert first == prepare(dict(past_slope='-2'), profile=profile)
    profile['version'] = '2'
    second = prepare(dict(past_slope=-2), profile=profile)
    assert second['profile_sha256'] != first['profile_sha256']
    assert second['features_sha256'] != first['features_sha256']


def test_invalid_profiles_and_batch_inputs():
    for profile in ({}, dict(DEFAULT_PROFILE, version=None), dict(DEFAULT_PROFILE, columns=[]),
                    dict(DEFAULT_PROFILE, columns=DEFAULT_PROFILE['columns'] * 2)):
        with pytest.raises(ValueError):
            prepare({}, profile=profile)
    with pytest.raises(ValueError):
        prepare_batch({})
