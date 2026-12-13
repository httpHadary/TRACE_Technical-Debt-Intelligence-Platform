import copy
import json
import subprocess
import sys
import shutil
from pathlib import Path
import pytest
from app.risk import run
from app.file_risk import build_bundle


def request():
    return dict(version='risk.handoff.v1', repository_id='repo', revision='a'*40,
                file_risk_bundle=None, removal_inputs=None, forecast_source=None)


def forecast_source(revision='a'*40, missing=False):
    return dict(version='persistence.observations.v1', source=dict(source_id='synthetic', kind='SYNTHETIC',
        description='engineering-only', permission='fictional', provenance='unit fixture'),
        horizons=dict(elapsed_day=[30,60,90]), observations=[dict(observation_id='obs', repository_id='repo',
        revision=revision, revision_index=0, observed_utc='2020-01-01T00:00:00Z', domain_id='domain', scope_id='scope',
        components=dict(maintainability=120, reliability=None if missing else 5, security=0))])


def test_absent_assets_are_truthful_and_invalid_contract_typed():
    output = run(request())
    assert output['status'] == 'COMPLETE'
    assert all(output[k]['status'] == 'NOT_CONFIGURED' for k in ('priority','removal','forecast','experimental_warnings'))
    assert run({**request(), 'probability': .5})['status'] == 'INVALID_INPUT'
    assert run({**request(), 'revision': 'main'})['status'] == 'INVALID_INPUT'
    json.dumps(output, allow_nan=False)


def test_forecast_uses_existing_persistence_and_restores_contract_import():
    sentinel = sys.modules.get('contracts')
    source = forecast_source()
    original = copy.deepcopy(source)
    output = run({**request(), 'forecast_source': source})
    assert output['forecast']['status'] == 'AVAILABLE'
    assert [r['prediction_minutes'] for r in output['forecast']['results']] == [125]*3
    assert output['forecast']['model'] == 'persistence'
    assert output['forecast']['current_accuracy'] == 'UNVALIDATED'
    assert source == original
    assert sys.modules.get('contracts') is sentinel
    assert output['priority']['status'] == 'NOT_CONFIGURED'


def test_missing_forecast_components_and_foreign_revision():
    output = run({**request(), 'forecast_source': forecast_source(missing=True)})
    assert output['forecast']['status'] == 'UNAVAILABLE'
    assert all(r['prediction_minutes'] is None for r in output['forecast']['results'])
    assert run({**request(), 'forecast_source': forecast_source('b'*40)})['forecast']['status'] == 'INVALID_INPUT'


def test_four_outputs_are_separate_and_bound_to_selection(tmp_path):
    repo = tmp_path / 'repo'
    repo.mkdir()
    def git(*args):
        return subprocess.run(['git','-C',str(repo),*args], check=True, text=True, capture_output=True).stdout.strip()
    git('init','-q')
    git('config','user.email','test@example.invalid')
    git('config','user.name','Synthetic')
    (repo/'a.py').write_text('print(1)\n')
    git('add','.')
    git('commit','-qm','synthetic')
    revision = git('rev-parse','HEAD')
    bundle = tmp_path/'bundle'
    build_bundle(repo, revision, bundle)
    inputs = dict(row_id='d'*64, text='TODO simplify')
    output = run({**request(), 'revision': revision, 'file_risk_bundle': str(bundle),
                  'forecast_source': forecast_source(revision), 'removal_inputs': [inputs]})
    assert output['priority']['results'][0]['priority']['level'] == 'Low'
    assert output['experimental_warnings']['results'][0]['warning']['status'] == 'UNSUPPORTED'
    assert output['removal']['status'] == 'NOT_CONFIGURED'
    assert output['forecast']['results'][0]['prediction_minutes'] == 125
    assert 'probability' not in json.dumps(output['priority'])
    assert run({**request(), 'file_risk_bundle': str(bundle)})['priority']['status'] == 'UNAVAILABLE'
    json.dumps(output, allow_nan=False)
    class InjectedEngineeringModel:
        def predict(self, requests):
            return [dict(row_id=r.row_id, task='comment_removal_risk', unit='probability',
                         values=[.1, .28, .496], interval_hazards=[.1, .2, .3]) for r in requests]
    provenance = dict(model_id='FICTIONAL_TEST_DOUBLE', artifact_sha256='e'*64,
                      training_data='none; deterministic test double', admission='NOT_PRODUCTION')
    injected = run({**request(), 'revision': revision, 'file_risk_bundle': str(bundle),
                    'removal_inputs': [inputs], 'forecast_source': forecast_source(revision)},
                   removal_model=InjectedEngineeringModel(), removal_provenance=provenance)
    assert injected['removal']['status'] == 'AVAILABLE'
    assert injected['priority'] == output['priority']
    assert injected['forecast'] == output['forecast']
    assert injected['experimental_warnings'] == output['experimental_warnings']


def prediction_fixture_root(service_root):
    for root in (service_root / 'tests/prediction', service_root / 'app/prediction-models/tests'):
        if all((root / name).is_file() for name in
               ('test_native_project_persistence.py', 'test_cfamily_native.py')):
            return root
    raise FileNotFoundError('Native and CFamily prediction fixtures not found')


@pytest.mark.parametrize('combined_layout', [False, True], ids=['current', 'combined-301'])
def test_legacy_adapter_accepts_existing_native_and_cfamily_sources(tmp_path, combined_layout, monkeypatch):
    """Reuse synthetic fixture builders, not a second native admission algorithm."""
    service_root = Path(__file__).parents[2]
    fixture_root = prediction_fixture_root(service_root)
    if combined_layout:
        combined = tmp_path / 'combined-service'
        moved_tests = combined / 'tests/prediction'
        moved_tests.mkdir(parents=True)
        for name in ('test_native_project_persistence.py', 'test_cfamily_native.py'):
            shutil.copyfile(fixture_root / name, moved_tests / name)
        combined_models = combined / 'app/prediction-models'
        combined_models.mkdir(parents=True)
        for name in ('prediction', 'contracts.py'):
            (combined_models / name).symlink_to(service_root / 'app/prediction-models' / name)
        assert not (combined_models / 'tests').exists()
        service_root = combined
        fixture_root = prediction_fixture_root(service_root)
        assert fixture_root == moved_tests
    root = service_root / 'app/prediction-models'
    if combined_layout:
        from app.risk import legacy_forecast
        monkeypatch.setattr(legacy_forecast, '_ROOT', root)
    script = '''
import importlib.util, json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
root, output, fixtures = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result
native = module('native_fixture', fixtures/'test_native_project_persistence.py')
cfamily = module('cfamily_fixture', fixtures/'test_cfamily_native.py')
a, b = output/'native', output/'cfamily'
a.mkdir(); b.mkdir()
source_a = native.source_from(native.fixture_archive(a))
f = cfamily.cfamily_fixture(b)
source_b = cfamily.ingest(f[0], f[1], f[2], 'native_sqale_index_minutes')
print(json.dumps([source_a, source_b]))
'''
    process = subprocess.run([sys.executable, '-c', script, str(root), str(tmp_path), str(fixture_root)],
                             check=True, text=True, capture_output=True)
    for source in json.loads(process.stdout):
        origin = source['observations'][-1]
        response = run({**request(), 'repository_id': origin['repository_id'],
                        'revision': origin['revision'], 'forecast_source': source})
        assert response['forecast']['status'] == 'AVAILABLE'
        assert all(row['origin_revision'] == origin['revision'] for row in response['forecast']['results'])


@pytest.mark.parametrize('statuses,expected', [
    (['OBSERVED', 'BLOCKED'], 'PARTIAL'), (['OBSERVED', 'PARTIAL'], 'PARTIAL'),
    (['OBSERVED', 'UNSUPPORTED'], 'AVAILABLE'), (['BLOCKED'], 'BLOCKED'),
])
def test_warning_aggregation_preserves_mixed_failures(monkeypatch, statuses, expected):
    import app.risk as risk
    rows = [dict(path=f'{i}.java', file_id=str(i), priority={'level': 'Low'}, evidence={},
                 ai={'status': status}) for i, status in enumerate(statuses)]
    monkeypatch.setattr(risk, 'verify_bundle', lambda path: dict(
        source={'repository_id': 'repo', 'revision': 'a'*40}, files=rows,
        manifest={'heuristic': 'review-priority-v1', 'bundle_id': 'fixture', 'model': {}}))
    response = run({**request(), 'file_risk_bundle': 'fixture', 'forecast_source': forecast_source()})
    assert response['experimental_warnings']['status'] == expected
    assert response['priority']['status'] == 'AVAILABLE'
    assert response['forecast']['status'] == 'AVAILABLE'
