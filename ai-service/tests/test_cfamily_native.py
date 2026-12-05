"""Synthetic CFamily native archive/persistence contracts; never a real scan."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
from threading import Thread

import http.client
import pytest

from contracts import write_json, read_json
from prediction.forecasting_multilanguage.contracts import DOMAIN_FIELDS, canonical, digest
from prediction.forecasting_multilanguage.cfamily_analysis.inventory import build_inventory, reconcile_scope
from prediction.forecasting_multilanguage.cfamily_analysis.compile_db import read_compile_database
from prediction.forecasting_multilanguage.cfamily_analysis.graph import dependency_graph
from prediction.forecasting_multilanguage.native_cfamily import (
    ARCHIVE_VERSION, FILE_METRICS, ROLES, SOURCE_VERSION, file_measure_digest,
    ingest, validate_admission)
from prediction.forecasting_mvp.api import create_server
from prediction.forecasting_mvp.persistence_flow import build, verify_presentation


def git(root, *args, day=None):
    env = dict(os.environ, GIT_AUTHOR_NAME='Synthetic', GIT_COMMITTER_NAME='Synthetic',
               GIT_AUTHOR_EMAIL='synthetic@example.invalid', GIT_COMMITTER_EMAIL='synthetic@example.invalid')
    if day:
        env.update(GIT_AUTHOR_DATE=day, GIT_COMMITTER_DATE=day)
    return subprocess.run(['git', '-C', str(root), *args], check=True,
                          capture_output=True, env=env).stdout.decode().strip()


def cfamily_fixture(tmp_path, *, no_file_measures=False,
                    sources=('src/main.c', 'src/main.cpp')):
    repo, archive = tmp_path/'repo', tmp_path/'archive'
    repo.mkdir(); archive.mkdir(); git(repo, 'init', '-q')
    (repo/'src').mkdir()
    for path in sources:
        (repo/path).write_text('int main() { return 0; }\n')
    (repo/'src/api.hpp').write_text('#pragma once\n')
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'synthetic cfamily', day='2024-01-01T00:00:00Z')
    sha = git(repo, 'rev-parse', 'HEAD')
    tree = git(repo, 'rev-parse', 'HEAD^{tree}')
    paths = sorted(['src/api.hpp', *sources])
    git_entries = []
    for item in git(repo, 'ls-tree', '-r', '-z', '--full-tree', sha).encode().split(b'\0'):
        if not item: continue
        metadata, raw_path = item.split(b'\t', 1)
        mode, object_type, object_id = metadata.decode().split()
        path = raw_path.decode()
        blob = subprocess.run(['git', '-C', str(repo), 'cat-file', 'blob', object_id],
                              check=True, capture_output=True).stdout
        git_entries.append(dict(path=path, mode=mode, object_type=object_type,
                                git_object_id=object_id, binary=b'\0' in blob))
    scope = dict(roots=['src'], excluded_paths=[],
                 review_status='REVIEWED_NO_UNRESOLVED_GENERATED_VENDOR_OR_NONCODE',
                 reviewer='Synthetic fixture author')
    registration = dict(repository_id='synthetic-cpp', family_id='synthetic-family',
        canonical_url='https://example.invalid/synthetic-cpp', tip_sha=sha,
        ref_observed_utc='2024-06-01T00:00:00Z', declared_languages=['cpp'], scope=scope)
    domain = {k: 'synthetic' for k in DOMAIN_FIELDS}
    for key in domain:
        if key.endswith('sha256'): domain[key] = 'a'*64
    domain.update(edition='DEVELOPER', build_mode='cfamily_compilation_database',
        metric_mode='STANDARD', metric_semantics='native_standard_remediation_minutes',
        scope_policy_sha256=digest(scope), analyzer_language='cpp',
        plugins=[dict(key='cfamily', language='cpp', version='synthetic-1', binary_sha256='b'*64)])
    command_db = read_compile_database([dict(directory=str(repo), file=unit,
        arguments=[('clang' if unit.endswith('.c') else 'clang++'), '-I', 'src',
                   '-D', 'SYNTHETIC=1', '-std=c++20', '-c', unit]) for unit in sources],
        repository_root=repo)
    build_evidence = dict(version='cfamily.build.evidence.v2', mode='COMPILATION_DATABASE',
        project_key='synthetic:cpp', analysis_id='synthetic-analysis', revision=sha,
        source_tree_sha=tree, compile_database=command_db)
    inventory = build_inventory(paths, repository_id=registration['repository_id'], revision=sha,
        source_tree_sha=tree, roots=scope['roots'], excluded_paths=scope['excluded_paths'])
    coverage_data = reconcile_scope(inventory, build_evidence,
        dict(status='SUCCESS', complete=True, translation_units=sorted(sources),
             included_headers=['src/api.hpp'], missing_context=[]))
    binding = dict(project_key='synthetic:cpp', analysis_id='synthetic-analysis', revision=sha,
                   source_tree_sha=tree)
    snapshot = '2024-02-01T00:00:00Z'
    source_measures = [dict(metric=k, value=str(i+5), unit='estimated_remediation_minutes')
                       for i, k in enumerate(('sqale_index', 'reliability_remediation_effort', 'security_remediation_effort'))]
    source_measures += [dict(metric='ncloc', value='2', unit='lines'),
                        dict(metric='ncloc_language_distribution', value='cpp=2', unit='native_language_distribution')]
    file_rows = []
    if not no_file_measures:
        for path in (*sources, 'src/api.hpp'):
            status = 'ANALYZED_TRANSLATION_UNIT' if path in sources else 'INCLUDED_HEADER'
            measures = [dict(metric=k, value=i+1, unit='estimated_remediation_minutes') for i, k in enumerate(FILE_METRICS)]
            proof = dict(project_key=binding['project_key'], analysis_id=binding['analysis_id'],
                         revision=sha, source_tree_sha=tree, snapshot_utc=snapshot,
                         measure_sha256=file_measure_digest(path=path, scope_status=status,
                             snapshot_utc=snapshot, binding=binding, measures=measures))
            file_rows.append(dict(path=path, language='cpp', scope_status=status,
                                  measures=measures, provenance=proof))
    docs = dict(
        measures=dict(binding, component=dict(key=binding['project_key'], qualifier='TRK', measures=source_measures)),
        inventory=dict(binding, git_files=paths, source_files=sorted(sources),
                       headers=['src/api.hpp'], reviewed_paths=paths, revision=sha,
                       source_tree_sha=tree, git_entries=git_entries),
        coverage=dict(binding, mode='COMPILATION_DATABASE', analyzer_status='SUCCESS',
                      translation_units=sorted(sources), included_headers=['src/api.hpp'],
                      complete=True, missing_context=[], coverage_sha256=coverage_data['coverage_sha256']),
        files=dict(binding, pagination_complete=True, snapshot_utc=snapshot, files=file_rows),
        scanner=dict(binding, version='synthetic-1', exit_code=0, sensors_complete=True,
                     ce_task_id='synthetic-ce', sensors=['cpp']),
        ce=dict(binding, version='synthetic-1', status='SUCCESS', task=dict(id='synthetic-ce',
            status='SUCCESS', analysisId=binding['analysis_id'], componentKey=binding['project_key'])),
        build=build_evidence,
        entitlement=dict(binding, edition='DEVELOPER', cfamily_entitled=True,
            license_evidence='SYNTHETIC license claim, not genuine entitlement',
            license_evidence_sha256=hashlib.sha256(b'SYNTHETIC license claim, not genuine entitlement').hexdigest(),
            plugin_key='cfamily', plugin_version='synthetic-1',
            verified_route='SYNTHETIC_FIXTURE_ONLY'),
        findings=dict(binding, version='cfamily.findings.v2', status='NOT_TESTED', tool='cppcheck',
                      tool_version=None, findings=[], failures=[], missing_context=[]),
        graph=dict(binding, version='cfamily.graph.evidence.v2',
                   graph=dependency_graph(nodes=paths, context='SYNTHETIC_FIXTURE')))
    index = dict(version=ARCHIVE_VERSION,
        source=dict(source_id='synthetic-cfamily-source', kind='SYNTHETIC',
                    description='Invented CFamily archive envelope.',
                    permission='Synthetic test-only claim.', provenance='No scanner ran.'),
        registration=registration, domain=domain,
        horizons=dict(revision_step=[3, 4, 12], elapsed_day=[30, 60, 90]), entries=[])
    entry = dict(binding, state_utc='2024-01-01T00:00:00Z', executed_utc='2024-02-01T00:00:00Z',
                 available_utc='2024-02-01T01:00:00Z', retrieved_utc='2024-02-02T00:00:00Z', artifacts={})
    proof = {}
    for role in ROLES:
        raw = (json.dumps(docs[role], sort_keys=True, separators=(',', ':'))).encode()
        rel = f'{role}.json'; (archive/rel).write_bytes(raw)
        entry['artifacts'][role] = dict(path=rel, sha256=hashlib.sha256(raw).hexdigest())
        proof[role] = raw.decode()
    index['entries'] = [entry]
    index_path = tmp_path/'index.json'; write_json(index_path, index)
    return index_path, archive, repo, index, docs, proof


def test_synthetic_cfamily_archive_enters_additive_persistence_and_file_risk(tmp_path):
    fixture = cfamily_fixture(tmp_path)
    source = ingest(fixture[0], fixture[1], fixture[2], 'native_total_principal_minutes')
    assert source['version'] == SOURCE_VERSION
    history, forecasts = __import__('prediction.forecasting_mvp.persistence_flow', fromlist=['derive']).derive(source)
    assert history[0]['stock_minutes'] == 18
    assert forecasts[0]['native']['file_measures'][0]['provenance']['analysis_id'] == 'synthetic-analysis'
    assert forecasts[0]['native']['file_measure_semantics'] == 'AUTHORITATIVE_SNAPSHOT_NOT_SUMMED'
    assert forecasts[0]['native']['project_measures']['sqale_index']['value'] == 5
    assert forecasts[0]['native']['project_measures']['reliability_remediation_effort']['value'] == 6
    bundle_root = tmp_path/'registry'; bundle_root.mkdir()
    manifest = build(source, bundle_root/'cfamily')
    assert verify_presentation(bundle_root/'cfamily') == manifest
    server = create_server(bundle_root, port=0)
    thread = Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port)
        conn.request('GET', f"/api/mvp/v1/bundles/{manifest['bundle_id']}/repositories/synthetic-cpp/file-risk")
        response = conn.getresponse(); body = json.loads(response.read()); conn.close()
        assert response.status == 200 and body['status'] == 'AVAILABLE'
        assert body['data'][0]['semantics'] == 'PER_FILE_NATIVE_MEASURES_NOT_SUMMED_NOT_PROJECT_FORECAST'
    finally:
        server.shutdown(); server.server_close(); thread.join()


def test_cfamily_file_measureless_project_is_admitted_but_file_view_unavailable(tmp_path):
    fixture = cfamily_fixture(tmp_path, no_file_measures=True)
    source = ingest(fixture[0], fixture[1], fixture[2], 'native_sqale_index_minutes')
    assert source['observations'][0]['native']['file_measures'] == []
    bundle_root = tmp_path/'registry'; bundle_root.mkdir()
    manifest = build(source, bundle_root/'project')
    server = create_server(bundle_root, port=0)
    thread = Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port)
        conn.request('GET', f"/api/mvp/v1/bundles/{manifest['bundle_id']}/repositories/synthetic-cpp/file-risk")
        response = conn.getresponse(); body = json.loads(response.read()); conn.close()
        assert response.status == 200 and body['status'] == 'UNAVAILABLE' and body['data'] is None
    finally:
        server.shutdown(); server.server_close(); thread.join()


@pytest.mark.parametrize('sources', [
    ('src/main.c',), ('src/main.cpp',), ('src/main.c', 'src/main.cpp'),
])
def test_c_and_cpp_standalone_and_mixed_native_archives(tmp_path, sources):
    fixture = cfamily_fixture(tmp_path, sources=sources)
    source = ingest(fixture[0], fixture[1], fixture[2], 'native_sqale_index_minutes')
    native = source['observations'][0]['native']
    assert native['analyzer_language'] == 'cpp'
    assert native['coverage']['expected_source_files'] == len(sources)
    assert native['coverage']['status'] == 'COMPLETE'


def test_git_inventory_cli_emits_v2_without_changing_frozen_scope(tmp_path):
    from prediction.forecasting_multilanguage.cli import main as mlmain
    fixture = cfamily_fixture(tmp_path)
    output = tmp_path/'inventory-v2.json'
    assert mlmain(['cfamily-inventory', '--git', str(fixture[2]), '--revision',
                   fixture[3]['registration']['tip_sha'], '--root', 'src',
                   '--output', str(output)]) == 0
    inventory = read_json(output)
    assert inventory['version'] == 'cfamily.inventory.v2'
    assert [row['path'] for row in inventory['entries']] == sorted(row['path'] for row in inventory['entries'])
    assert inventory['revision'] == fixture[3]['registration']['tip_sha']


@pytest.mark.parametrize('mutation,match', [
    ('entitlement', 'entitlement'), ('scanner', 'scanner'), ('coverage', 'coverage'),
    ('build', 'hash'), ('file_digest', 'digest'), ('partial_file', 'Complete analyzed'),
])
def test_invalid_or_partial_cfamily_archive_fails_closed(tmp_path, mutation, match):
    fixture = cfamily_fixture(tmp_path)
    index_path, archive, repo, index, docs, proof = fixture
    if mutation == 'entitlement':
        docs['entitlement']['edition'] = 'COMMUNITY'
    elif mutation == 'scanner':
        docs['scanner']['exit_code'] = 1
    elif mutation == 'coverage':
        docs['coverage']['complete'] = False
    elif mutation == 'build':
        docs['build']['compile_database']['database_raw'] = '[]'
    elif mutation == 'file_digest':
        docs['files']['files'][0]['provenance']['measure_sha256'] = 'd'*64
    elif mutation == 'partial_file':
        docs['files']['files'].pop()
    entry = index['entries'][0]
    for role in ROLES:
        raw = json.dumps(docs[role], sort_keys=True, separators=(',', ':')).encode()
        (archive/entry['artifacts'][role]['path']).write_bytes(raw)
        entry['artifacts'][role]['sha256'] = hashlib.sha256(raw).hexdigest()
    write_json(index_path, index)
    with pytest.raises(ValueError, match=match):
        ingest(index_path, archive, repo, 'native_sqale_index_minutes')


def test_cfamily_mode_and_entitlement_cannot_fall_back_to_native_v1(tmp_path):
    from prediction.forecasting_multilanguage.native_project import registration as v1_registration
    fixture = cfamily_fixture(tmp_path)
    reg = deepcopy(fixture[3]['registration'])
    with pytest.raises(ValueError, match='CFamily'):
        v1_registration(dict(repository_id=reg['repository_id'], family_id=reg['family_id'],
            canonical_url=reg['canonical_url'], tip_sha=reg['tip_sha'],
            ref_observed_utc=reg['ref_observed_utc'], declared_languages=['cpp'], scope=reg['scope']))
    admission = dict(version=ARCHIVE_VERSION, registration=fixture[3]['registration'],
        domain=fixture[3]['domain'], entries=fixture[3]['entries'], evidence=[fixture[4]])
    with pytest.raises(ValueError, match='revision_sequence'):
        validate_admission(admission)
