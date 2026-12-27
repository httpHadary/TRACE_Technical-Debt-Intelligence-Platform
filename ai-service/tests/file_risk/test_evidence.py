import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.file_risk.core import (build_bundle, verify_bundle, git_activity, _priority, _status,
                                _digest, FileRiskError, _ai_for_file)
from app.file_risk.tesoro import TesoroInference


def git(repo, *args, date=None):
    env = dict(os.environ)
    if date:
        env.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
    return subprocess.run(['git', '-C', str(repo), *args], env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


def repo_at(tmp_path):
    repo = tmp_path / 'repo'
    repo.mkdir()
    git(repo, 'init', '-q')
    git(repo, 'config', 'user.email', 'test@example.invalid')
    git(repo, 'config', 'user.name', 'Synthetic')
    (repo / 'a.py').write_text('first\n')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'initial', date='2020-01-01T00:00:00Z')
    return repo, git(repo, 'rev-parse', 'HEAD')


def test_selected_revision_excludes_descendants_branches_and_future_ancestors(tmp_path):
    repo, first = repo_at(tmp_path)
    (repo / 'a.py').write_text('future ancestor\n')
    git(repo, 'commit', '-qam', 'future timestamp', date='2020-12-01T00:00:00Z')
    future = git(repo, 'rev-parse', 'HEAD')
    git(repo, 'commit', '--allow-empty', '-qm', 'selected', date='2020-02-01T00:00:00Z')
    selected = git(repo, 'rev-parse', 'HEAD')
    (repo / 'a.py').write_text('descendant with backdated time\n')
    git(repo, 'commit', '-qam', 'later descendant', date='2020-01-15T00:00:00Z')
    git(repo, 'checkout', '-qb', 'unrelated-to-selection', first)
    (repo / 'a.py').write_text('side branch with in-window timestamp\n')
    git(repo, 'commit', '-qam', 'other branch', date='2020-01-20T00:00:00Z')
    build_bundle(repo, selected, tmp_path / 'bundle')
    row = verify_bundle(tmp_path / 'bundle')['files'][0]
    assert row['git']['commits_90d'] == 1
    assert [r['revision'] for r in row['git']['recent_commits']] == [first]
    assert future not in json.dumps(row)
    assert row['git']['provenance']['revision'] == selected
    assert git_activity(repo, 'not-present.py', 1580515200, selected)['status'] == 'MISSING'


@pytest.mark.parametrize('source_revision,repository_id', [(None, 'repo'), ('b'*40, 'repo'), ('MATCH', 'foreign')])
def test_unbound_sonar_never_enters_priority(tmp_path, source_revision, repository_id):
    repo, revision = repo_at(tmp_path)
    measures = tmp_path / 'measures.json'
    measures.write_text(json.dumps([dict(file_path='a.py', sqale_index=10000,
        source_revision=revision if source_revision == 'MATCH' else source_revision, repository_id=repository_id),
        dict(file_path='foreign.py', sqale_index=10000, source_revision=revision, repository_id='repo')]))
    build_bundle(repo, revision, tmp_path / 'bundle', measures)
    bundle = verify_bundle(tmp_path / 'bundle')
    assert len(bundle['files']) == 1
    assert bundle['files'][0]['sonar']['maintainability_debt_minutes']['value'] is None
    assert bundle['files'][0]['priority']['level'] == 'Low'
    assert bundle['source']['rejected_paths'] == ['foreign.py']


def test_shallow_history_is_unknown_without_sonar(tmp_path):
    repo, revision = repo_at(tmp_path)
    clone = tmp_path / 'shallow'
    subprocess.run(['git', 'clone', '-q', '--depth', '1', repo.as_uri(), str(clone)], check=True)
    build_bundle(clone, revision, tmp_path / 'bundle')
    row = verify_bundle(tmp_path / 'bundle')['files'][0]
    assert row['git']['status'] == 'MISSING'
    assert row['priority']['level'] == 'Unknown'


@pytest.mark.parametrize('debt,commits,churn,level', [
    (120, 0, 0, 'High'), (30, 10, 0, 'High'), (None, 15, 1000, 'High'),
    (30, 0, 0, 'Medium'), (None, 5, 0, 'Medium'), (None, 1, 200, 'Medium'),
    (0, 0, 0, 'Low'), (None, None, 0, 'Unknown')])
def test_original_priority_thresholds(debt, commits, churn, level):
    sonar = dict(maintainability_debt_minutes=_status(debt))
    activity = dict(status='OBSERVED' if commits is not None else 'MISSING', commits_90d=commits,
                    lines_added_90d=churn, lines_removed_90d=0)
    assert _priority(sonar, activity)['level'] == level


def test_integrity_checks_rehashed_semantic_tamper_and_symlinks(tmp_path):
    repo, revision = repo_at(tmp_path)
    root = tmp_path / 'bundle'
    build_bundle(repo, revision, root)
    rows = json.loads((root / 'files.json').read_text())
    rows[0]['priority']['level'] = 'High'
    (root / 'files.json').write_text(json.dumps(rows))
    manifest = json.loads((root / 'manifest.json').read_text())
    manifest['artifacts']['files.json'] = _digest(rows)
    manifest['bundle_id'] = _digest(dict(schema_version=manifest['schema_version'], files=rows,
        source=manifest['source'], model=manifest['model'], heuristic=manifest['heuristic']))
    (root / 'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(FileRiskError, match='priority policy'):
        verify_bundle(root)
    link = tmp_path / 'link'
    link.symlink_to(root, target_is_directory=True)
    with pytest.raises(FileRiskError, match='Real bundle'):
        verify_bundle(link)


def test_tesoro_missing_assets_and_pin_are_blocked_without_runtime(tmp_path, monkeypatch):
    import app.file_risk.core as core
    monkeypatch.setattr(core, 'extract_java_methods', lambda *a: [])
    inference = TesoroInference(revision='a'*40)
    assert _ai_for_file('A.java', 'class A {}', inference)['status'] == 'BLOCKED'
    assert _ai_for_file('a.py', '', inference)['status'] == 'UNSUPPORTED'
    with pytest.raises(FileRiskError, match='PINNED'):
        TesoroInference(local_path=tmp_path)._load()
    (tmp_path / 'config.json').write_text('{}')
    (tmp_path / 'model.safetensors').write_bytes(b'SYNTHETIC_NOT_A_CHECKPOINT')
    (tmp_path / 'pytorch_model.bin').write_bytes(b'NEVER_LOAD')
    with pytest.raises(FileRiskError, match='PICKLE'):
        TesoroInference(revision='a'*40, local_path=tmp_path)._load()


def test_mocked_neural_boundary_is_offline_and_safetensors_only(tmp_path, monkeypatch):
    (tmp_path / 'config.json').write_text('{}')
    (tmp_path / 'model.safetensors').write_bytes(b'SYNTHETIC_MOCK_NOT_A_CHECKPOINT')
    calls = []
    class Loader:
        @staticmethod
        def from_pretrained(path, **kwargs):
            calls.append((path, kwargs))
            return SimpleNamespace(config=SimpleNamespace(num_labels=4), eval=lambda: None)
    monkeypatch.setitem(sys.modules, 'transformers', SimpleNamespace(
        AutoTokenizer=Loader, AutoModelForSequenceClassification=Loader))
    inference = TesoroInference(revision='a'*40, local_path=tmp_path)
    inference._load()
    assert len(calls) == 2
    assert all(c[1]['local_files_only'] and not c[1]['trust_remote_code'] for c in calls)
    assert calls[1][1]['use_safetensors'] is True
    assert inference.provenance()['asset_sha256']['model.safetensors']
    assert inference.provenance()['license_status'] == 'CHECKPOINT_LICENSE_UNRESOLVED'


def test_mocked_neural_prediction_bounds_and_separate_priority(monkeypatch):
    from contextlib import nullcontext
    inference = TesoroInference(revision='a'*40, max_methods=1)
    class Logits(list):
        shape = (1, 4)

    logits = Logits([[1, 2, 3, 4]])
    inference._model = lambda **kwargs: SimpleNamespace(logits=logits)
    inference._tokenizer = lambda *args, **kwargs: {}

    def isfinite(value):
        assert value is logits
        return SimpleNamespace(all=lambda: SimpleNamespace(item=lambda: True))

    def sigmoid(value):
        assert value == logits[0]
        return SimpleNamespace(tolist=lambda: [.8, .2, .1, .9])

    monkeypatch.setitem(sys.modules, 'torch', SimpleNamespace(no_grad=nullcontext, isfinite=isfinite, sigmoid=sigmoid))
    method = dict(method_id='a'*64, name='charge', start_line=1, end_line=2, source='void charge() {}')
    rows, failures = inference.predict([method, {**method, 'method_id': 'b'*64}])
    assert rows[0]['predicted_labels'] == ['DESIGN', 'TEST']
    assert failures[0]['error'] == 'METHOD_LIMIT_EXCEEDED'
    assert len(rows) == 1 and len(rows[0]['input_sha256']) == 64
    sonar = dict(maintainability_debt_minutes=_status(0))
    assert _priority(sonar, dict(status='MISSING'))['level'] == 'Low'


def test_unbound_issues_are_not_returned_as_verified_evidence(tmp_path):
    repo, revision = repo_at(tmp_path)
    issues = tmp_path / 'issues.json'
    issues.write_text(json.dumps([dict(file_path='a.py', message='foreign issue',
        repository_id='foreign', source_revision=revision, effort='8h')]))
    build_bundle(repo, revision, tmp_path / 'bundle', sonar_issues=issues)
    row = verify_bundle(tmp_path / 'bundle')['files'][0]
    assert row['sonar']['issues'] == []
    assert row['sonar']['rejected_issues'][0]['status'] == 'REJECTED'
    assert row['sonar']['maintainability_debt_minutes']['value'] is None


def test_optional_parser_absence_is_blocked(monkeypatch):
    monkeypatch.setitem(sys.modules, 'javalang', None)
    result = _ai_for_file('A.java', 'class A {}', TesoroInference(revision='a'*40))
    assert result['status'] == 'BLOCKED'
    assert 'optional javalang' in result['reason']


@pytest.mark.parametrize('read_error', [None, OSError('synthetic read failure')], ids=['non-utf8-git', 'os-read-error'])
def test_optional_source_failure_preserves_priority_bundle(tmp_path, monkeypatch, read_error):
    import app.file_risk.core as core
    from app.risk import run
    repo, _ = repo_at(tmp_path)
    (repo / 'A.java').write_bytes(b'class A { // non-UTF8: \xff\n}\n')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'non-UTF8 source', date='2020-01-02T00:00:00Z')
    revision = git(repo, 'rev-parse', 'HEAD')
    baseline, optional = tmp_path / 'baseline', tmp_path / 'optional'
    build_bundle(repo, revision, baseline)
    if read_error:
        def failed_read(*args):
            raise read_error
        monkeypatch.setattr(core, '_source_text', failed_read)
    build_bundle(repo, revision, optional, model_id=core.TESORO_CODEBERT,
                 model_revision='a'*40, experimental_ai=True)
    before = {r['path']: r for r in verify_bundle(baseline)['files']}
    after = {r['path']: r for r in verify_bundle(optional)['files']}
    assert after['A.java']['ai']['status'] == 'BLOCKED'
    assert ('OSError' if read_error else 'UnicodeDecodeError') in after['A.java']['ai']['reason']
    for path in before:
        for key in ('priority', 'sonar', 'git', 'evidence'):
            assert after[path][key] == before[path][key]
    response = run(dict(version='risk.handoff.v1', repository_id=repo.name, revision=revision,
                        file_risk_bundle=str(optional), removal_inputs=[], forecast_source=None))
    assert response['priority']['status'] == 'AVAILABLE'
    assert response['experimental_warnings']['status'] == 'BLOCKED'
    assert response['removal']['status'] == 'NOT_CONFIGURED'


def test_imports_do_not_require_optional_ml_packages():
    script = '''
import sys
for name in ('numpy', 'sklearn', 'torch', 'transformers', 'javalang'):
    sys.modules[name] = None
from app.file_risk import build_bundle
from app.risk import run
assert callable(build_bundle) and callable(run)
'''
    subprocess.run([sys.executable, '-c', script], check=True, cwd=Path(__file__).parents[2])


def test_java_method_spans_isolate_overloads_and_brace_literals():
    from app.file_risk.core import extract_java_methods

    source = 'class A { int size() { /* } */ return 0; } int size(char c) { return c == \'}\' ? 1 : 2; } }'
    first, second = extract_java_methods(source, 'A.java')
    assert first['source'] == 'int size() { /* } */ return 0; }'
    assert second['source'] == "int size(char c) { return c == '}' ? 1 : 2; }"
    assert first['method_id'] != second['method_id']


def test_java_source_review_bundle_preserves_evidence(tmp_path):
    repo, _ = repo_at(tmp_path)
    (repo / 'A.java').write_text(
        'class A {\n'
        '    private static final int RATE = 5;\n'
        '    static int charge(int n) { return n * RATE; }\n'
        '    static int store(int n) { return n * 5; }\n'
        '}\n'
    )
    git(repo, 'add', 'A.java')
    git(repo, 'commit', '-qm', 'Add Java policy copies')
    revision = git(repo, 'rev-parse', 'HEAD')
    out = tmp_path / 'bundle'
    build_bundle(repo, revision, out, actionable=True)
    rows = {row["path"]: row for row in verify_bundle(out)['files']}
    finding, = rows['A.java']['actionable']['findings']
    assert (finding['rule'], finding['start'], finding['related_line']) == ('COPIED_LOCAL_POLICY', 4, 3)
    assert rows['a.py']['actionable']['status'] == 'UNSUPPORTED'
    assert rows['a.py']['priority']['level'] == 'Unknown'


def test_java_file_risk_handoff_with_removed_satd_model(monkeypatch):
    from app.risk import run

    monkeypatch.setitem(sys.modules, 'app.satd_removal', None)
    request = dict(version='risk.handoff.v1', repository_id='java', revision='a' * 40,
                   file_risk_bundle=None, removal_inputs=[{'comment_id': 'a' * 64}], forecast_source=None)
    result = run(request)
    assert result['status'] == 'COMPLETE'
    assert result['removal']['reason'] == 'SATD_REMOVAL_UNAVAILABLE'
    assert run(dict(request, removal_inputs=None))['removal']['status'] == 'NOT_CONFIGURED'
