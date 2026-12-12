"""The five original upstream focused tests, with relocated imports/resources.

Fixtures now include required repository/revision proof on synthetic Sonar rows.
"""
import csv
import json
import subprocess
import shutil
from pathlib import Path
from threading import Thread
import http.client
import pytest

from app.file_risk.core import build_bundle, safe_file_path, verify_bundle, FileRiskError
from app.file_risk.api import create_server


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def fixture_repo(tmp_path):
    repo = tmp_path / 'demo-repo'
    repo.mkdir()
    git(repo, 'init', '-q')
    git(repo, 'config', 'user.email', 'test@example.invalid')
    git(repo, 'config', 'user.name', 'File Risk Test')
    (repo / 'src').mkdir()
    (repo / 'src/PaymentService.java').write_text('class PaymentService { void charge() { return; } }\n')
    (repo / 'src/auth.py').write_text('def authenticate(user):\n    return user\n')
    (repo / 'src/utils.ts').write_text('export const normalize = (x: string) => x.trim();\n')
    git(repo, 'add', '.')
    git(repo, 'commit', '-q', '-m', 'initial files')
    return repo, git(repo, 'rev-parse', 'HEAD')


def sonar_fixture(tmp_path, repo, revision):
    path = tmp_path / 'measures.csv'
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['file_path', 'language', 'sqale_index', 'code_smells', 'repository_id', 'source_revision'])
        writer.writeheader()
        for name, language, debt, smells in [('PaymentService.java', 'Java', '240', '4'),
                                            ('auth.py', 'Python', '85', '2'), ('utils.ts', 'TypeScript', '0', '0')]:
            writer.writerow(dict(file_path='src/' + name, language=language, sqale_index=debt,
                                 code_smells=smells, repository_id=repo.name, source_revision=revision))
    issues = tmp_path / 'issues.json'
    issues.write_text(json.dumps({'issues': [{'component': 'src/PaymentService.java', 'severity': 'MAJOR',
        'type': 'CODE_SMELL', 'message': 'Synthetic issue', 'line': 1, 'repository_id': repo.name, 'source_revision': revision}]}))
    return path, issues


def test_file_risk_preserves_zero_and_separates_sources(tmp_path):
    repo, revision = fixture_repo(tmp_path)
    measures, issues = sonar_fixture(tmp_path, repo, revision)
    bundle = build_bundle(repo, revision, tmp_path / 'bundle', measures, issues)
    verified = verify_bundle(tmp_path / 'bundle')
    rows = {row['path']: row for row in verified['files']}
    assert rows['src/PaymentService.java']['sonar']['maintainability_debt_minutes']['value'] == 240
    assert rows['src/utils.ts']['sonar']['maintainability_debt_minutes']['value'] == 0
    assert rows['src/PaymentService.java']['priority']['level'] == 'High'
    assert 'AI' not in rows['src/PaymentService.java']['priority']['reason']
    assert rows['src/PaymentService.java']['ai']['status'] == 'NOT_RUN'
    assert rows['src/PaymentService.java']['git']['commits_90d'] == 1
    assert rows['src/PaymentService.java']['git']['lines_added_90d'] > 0
    assert rows['src/PaymentService.java']['git']['file_age_utc']
    assert rows['src/auth.py']['ai']['status'] == 'UNSUPPORTED'
    assert rows['src/PaymentService.java']['sonar']['issues'][0]['severity'] == 'MAJOR'
    assert str(tmp_path) not in json.dumps(verified)
    assert bundle['schema_version'] == 'file-risk.v1'


def test_tesoro_requires_explicit_experimental_opt_in(tmp_path):
    repo, revision = fixture_repo(tmp_path)
    measures, issues = sonar_fixture(tmp_path, repo, revision)
    with pytest.raises(FileRiskError, match='experimental_ai opt-in'):
        build_bundle(repo, revision, tmp_path / 'blocked', measures, issues,
                     model_id='NamCyan/codebert-base-technical-debt-code-tesoro')


def test_file_risk_rejects_path_traversal():
    for value in ('../secret', '/absolute', 'src\\bad.py'):
        with pytest.raises(FileRiskError):
            safe_file_path(value)


def test_file_risk_api_filters_and_details(tmp_path):
    repo, revision = fixture_repo(tmp_path)
    measures, issues = sonar_fixture(tmp_path, repo, revision)
    registry = tmp_path / 'registry'
    registry.mkdir()
    manifest = build_bundle(repo, revision, registry / 'risk', measures, issues)
    server = create_server(registry, port=0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        def request(path, method='GET', host='127.0.0.1'):
            conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            conn.request(method, path, headers={'Host': host})
            response = conn.getresponse()
            body = response.read()
            result = json.loads(body) if response.getheader('Content-Type', '').startswith('application/json') else body.decode()
            conn.close()
            return response.status, result
        prefix = '/api/mvp/v1/file-risk/bundles/' + manifest['bundle_id']
        assert request('/api/mvp/v1/file-risk/bundles')[1][0]['bundle_id'] == manifest['bundle_id']
        status, rows = request(prefix + '/files?priority=High&sort=debt&order=desc')
        assert status == 200 and rows[0]['path'] == 'src/PaymentService.java'
        status, detail = request(prefix + '/files/' + rows[0]['file_id'])
        assert status == 200 and detail['sonar']['issues']
        assert request('/file-risk.html')[0] == 200
        assert request(prefix, method='POST')[0] == 405
        assert request(prefix, host='foreign.example')[0] == 403
        assert request(prefix + '/files/not-a-file')[0] == 404
        assert request(prefix + '/files?sort=bad')[0] == 422
        assert request(prefix + '/files?priority=High&priority=Low')[0] == 422
        assert request(prefix + '/files?language=Python&repository=demo-repo')[1][0]['path'] == 'src/auth.py'
        (registry / 'risk' / 'files.json').write_text('[]')
        assert request(prefix + '/files')[0] == 409
        # Valid JSON is not necessarily a manifest object: never disconnect.
        for malformed in ('[]', 'null', '"not-an-object"'):
            (registry / 'risk' / 'manifest.json').write_text(malformed)
            assert request('/api/mvp/v1/file-risk/bundles')[0] == 409
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_file_risk_dashboard_has_empty_filter_placeholders():
    script = Path(__file__).resolve().parents[2] / 'app/file_risk/static/file-risk.js'
    assert "option.value=''" in script.read_text()
    assert 'Experimental AI warnings (not used for priority)' in script.read_text()


def test_dashboard_bundle_state_with_node():
    node = shutil.which('node')
    if node is None:
        pytest.skip('Node is required for the dashboard state regression')
    subprocess.run([node, str(Path(__file__).with_name('test_dashboard_state.cjs'))], check=True)
