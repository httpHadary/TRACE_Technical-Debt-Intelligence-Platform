from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest
from app.orchestration.orchestrator.runner import run_analysis
from app.preprocessing import DEFAULT_PROFILE


def request(commit='a' * 40):
    return dict(version='trace.analysis.v1', analysis_id='analysis-1', repository_id='sample',
                commit_sha=commit, columns={c['name']: 1 for c in DEFAULT_PROFILE['columns']},
                observations=dict(version='persistence.observations.v1',
                    source=dict(source_id='sample-source', kind='SYNTHETIC', description='Offline fixture',
                                permission='Test-only synthetic fixture', provenance='Authored offline'),
                    horizons=dict(revision_step=[3, 4, 12]), observations=[dict(
                        observation_id='o1', repository_id='sample', revision=commit, revision_index=0,
                        observed_utc='2020-01-09T00:00:00Z', domain_id='analyzer-v1', scope_id='production',
                        components=dict(maintainability=60, reliability=30, security=10))]))


class Predictor:
    def __init__(self):
        self.calls = []

    def classify(self, comment):
        self.calls.append(comment)
        return dict(is_satd='TODO' in comment, category='DESIGN' if 'TODO' in comment else None, score=.7)


def test_offline_connected_real_git_snapshot_and_predictor_reuse(sandbox):
    target = sandbox['repo'] / sandbox['paths'][0]
    target.write_text('package com.acme.core;\nclass A {\n // TODO refactor\n // ordinary\n}\n')
    sandbox['git']('add', '.')
    sandbox['git']('commit', '-m', 'comments', date='2023-01-02T00:00:00Z')
    commit = sandbox['git']('rev-parse', 'HEAD')
    import modules
    payload = request(commit)
    payload['observations']['observations'][0]['observed_utc'] = '2023-01-09T00:00:00Z'
    payload['satd'] = dict(detector='codebert', snapshot=dict(repo_path=str(sandbox['repo']),
        snapshot_time_utc='2023-01-09T00:00:00Z', module_strategy=modules.detect_strategy(sandbox['repo'], commit)))
    original = deepcopy(payload)
    # Working tree content must never replace the selected committed snapshot.
    target.write_text('class A { // TODO uncommitted\n}\n')
    before = target.read_bytes()
    predictor = Predictor()
    result = run_analysis(payload, satd_predictor=predictor)
    assert payload == original and target.read_bytes() == before
    assert result['status'] == 'AVAILABLE'
    assert predictor.calls == ['// TODO refactor', '// ordinary']
    assert result['satd']['snapshot']['commit_sha'] == commit
    assert result['satd']['evidence'][0]['line_start'] == 3
    assert result['satd']['evidence'][0]['classification']['label'] == 'SATD'
    assert result['satd']['evidence'][0]['classification']['score_type'] == 'uncalibrated_model_score'
    assert all(e['remediation_minutes'] is None for e in result['satd']['evidence'])
    assert [f['prediction_minutes'] for f in result['forecast']['forecasts']] == [100] * 3
    assert all(f['endpoint_utc'] is None and f['horizon_unit'] == 'revision_step' for f in result['forecast']['forecasts'])
    assert result['summary']['risk_score'] is None
    json.dumps(result, allow_nan=False)


def test_no_neural_assets_and_explicit_rules():
    payload = request()
    payload['satd'] = dict(comments=[dict(text='// TODO refactor')])
    result = run_analysis(payload)
    assert result['satd']['status'] == 'NOT_CONFIGURED'
    assert result['satd']['evidence'] == []
    assert result['forecast']['model'] == 'persistence'
    payload['satd']['detector'] = 'rules'
    result = run_analysis(payload)
    assert result['satd']['status'] == 'AVAILABLE'
    assert result['satd']['evidence'][0]['classification_status'] == 'CANDIDATE'
    assert 'score' not in result['satd']['evidence'][0]


def test_local_load_once_and_explicit_failure(monkeypatch, tmp_path):
    from app.satd import api
    payload = request()
    payload['satd'] = dict(model_path=str(tmp_path), comments=[dict(text='one'), dict(text='two')])
    loaded = []
    predictor = Predictor()
    monkeypatch.setattr(api, 'load_predictor', lambda path: loaded.append(path) or predictor)
    assert run_analysis(payload)['satd']['status'] == 'AVAILABLE'
    assert loaded == [str(tmp_path)] and predictor.calls == ['one', 'two']
    def fail(path):
        raise OSError('no local weights')
    monkeypatch.setattr(api, 'load_predictor', fail)
    result = run_analysis(payload)
    assert result['satd']['status'] == 'UNAVAILABLE'
    assert result['satd']['errors'][0]['code'] == 'MODEL_LOAD_FAILED'
    assert result['forecast']['status'] == 'AVAILABLE'


def test_inference_failure_and_no_labels_sent_to_predictor():
    class Failing:
        def classify(self, text):
            assert text == 'ordinary'
            raise RuntimeError('inference failure')
    payload = request()
    payload['satd'] = dict(comments=[dict(text='ordinary', label='SATD', category='DEFECT')])
    result = run_analysis(payload, satd_predictor=Failing())
    assert result['satd']['status'] == 'UNAVAILABLE'
    assert result['satd']['evidence'] == [] and result['errors']


def test_latest_missing_never_substitutes_older_or_zero():
    payload = request()
    older = payload['observations']['observations'][0]
    latest = dict(deepcopy(older), observation_id='o2', revision='b' * 40,
                  revision_index=1, observed_utc='2020-01-10T00:00:00Z')
    latest['components']['security'] = None
    payload['observations']['observations'].append(latest)
    payload['commit_sha'] = latest['revision']
    result = run_analysis(payload)
    assert result['forecast']['status'] == 'UNAVAILABLE'
    assert all(f['prediction_minutes'] is None for f in result['forecast']['forecasts'])
    assert result['forecast']['history'][-1]['change_status'] == 'INCOMPARABLE'


def test_domain_change_is_incomparable_and_identity_mismatch_rejected():
    payload = request('b' * 40)
    latest = payload['observations']['observations'][0]
    older = dict(deepcopy(latest), observation_id='old', revision='a' * 40,
                 revision_index=-0, observed_utc='2020-01-01T00:00:00Z', domain_id='older-domain')
    latest['revision_index'] = 1
    payload['observations']['observations'].insert(0, older)
    assert run_analysis(payload)['forecast']['history'][-1]['change_status'] == 'INCOMPARABLE'
    payload['commit_sha'] = 'c' * 40
    assert run_analysis(payload)['forecast']['errors'][0]['code'] == 'INVALID_OBSERVATIONS'
    payload['commit_sha'] = latest['revision']
    payload['repository_id'] = 'wrong'
    assert run_analysis(payload)['forecast']['status'] == 'UNAVAILABLE'


def test_invalid_columns_or_profiles_never_become_model_vectors():
    payload = request()
    payload['columns']['ncloc_t0'] = 999
    payload['columns']['TD_3w'] = 123
    result = run_analysis(payload)
    assert result['features']['status'] == 'INVALID'
    assert not result['features']['prediction_eligible']
    # Persistence uses independently validated observation stock, not this vector.
    assert result['forecast']['status'] == 'AVAILABLE'
    payload['profile'] = {}
    assert run_analysis(payload)['features']['status'] == 'INVALID'


def test_invoke_facade_and_unconfigured_or_malformed_observations():
    from app.orchestration.orchestrator.graph import analysis_graph
    payload = request()
    del payload['observations']
    assert analysis_graph.invoke(payload)['forecast']['reason'] == 'EXPLICIT_OBSERVATIONS_REQUIRED'
    payload['observations'] = []
    result = run_analysis(payload)
    assert result['forecast']['status'] == 'UNAVAILABLE'
    assert result['forecast']['errors'][0]['reason'] == 'Observation source must be a JSON object'


def test_thin_launcher_and_import_without_optional_dependencies(tmp_path):
    root = Path(__file__).resolve().parents[2]
    path = tmp_path / 'request.json'
    path.write_text(json.dumps(request()))
    completed = subprocess.run([sys.executable, str(root / 'main.py'), str(path)], capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout)['forecast']['forecasts'][0]['prediction_minutes'] == 100
    code = '''
import sys
for module in ('torch', 'transformers', 'langgraph', 'networkx', 'pandas', 'numpy'):
    sys.modules[module] = None
from app.orchestration.orchestrator.runner import run_analysis
from app.orchestration.orchestrator.graph import analysis_graph
from app.satd.satd_inference import build_output_record
'''
    completed = subprocess.run([sys.executable, '-c', code], cwd=root, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr


@pytest.mark.parametrize('change', [dict(version='v0'), dict(commit_sha='main'), dict(profile=None),
                                  dict(columns=[]), dict(satd=dict(detector='unknown')),
                                  dict(satd={}), dict(satd=dict(comments=[], model_version=None))])
def test_invalid_request_contract(change):
    payload = request()
    payload.update(change)
    with pytest.raises(ValueError):
        run_analysis(payload)
