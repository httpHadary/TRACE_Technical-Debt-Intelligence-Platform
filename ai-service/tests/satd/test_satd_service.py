import hashlib
import sys
from pathlib import Path

import pytest

SATD_DIR = Path(__file__).resolve().parents[2] / 'app' / 'satd'
sys.path.insert(0, str(SATD_DIR))
import satd_service as satd

import modules
from contracts import read_json, write_json


def add_revision(sandbox, contents_by_path):
    for path, content in contents_by_path.items():
        file_path = sandbox['repo'] / path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            file_path.write_bytes(content)
        else:
            file_path.write_text(content, encoding='utf-8')
    sandbox['git']('add', '.')
    sandbox['git']('commit', '-m', 'SATD fixture revision', date='2020-01-02T00:00:00Z')
    return sandbox['git']('rev-parse', 'HEAD')


def mapper_for(sandbox, commit):
    decision = modules.detect_strategy(sandbox['repo'], commit)
    return modules.mapper_for_commit(sandbox['repo'], commit, decision)


def test_tree_sitter_returns_all_comments_and_ignores_literals():
    text = '''class A {
  String url = "// not a comment";
  String block = """/* not a comment */
  TODO in a text block""";
  // TODO real comment
  /* FIXME real
     comment */
}
'''
    comments = satd.extract_java_comments(text)
    assert [item['start_line'] for item in comments] == [5, 6]
    assert [item['end_line'] for item in comments] == [5, 7]
    assert 'TODO real' in comments[0]['text']
    assert 'FIXME real' in comments[1]['text']


def test_unterminated_comment_or_literal_is_unavailable():
    with pytest.raises(satd.ExtractionUnavailable, match='TREE_SITTER_PARSE_ERROR'):
        satd.extract_java_comments('class A { /* TODO')
    with pytest.raises(satd.ExtractionUnavailable, match='TREE_SITTER_PARSE_ERROR'):
        satd.extract_java_comments('class A { String s = "// TODO; }')
    with pytest.raises(satd.ExtractionUnavailable, match='TREE_SITTER_PARSE_ERROR'):
        satd.extract_java_comments(r'class A { \u002f\u002f TODO hidden comment')


@pytest.mark.parametrize('newline', ['\n', '\r\n', '\r'])
def test_comment_physical_lines_are_portable(newline):
    comments = satd.extract_java_comments(newline.join(['class A {', '// TODO one', '// FIXME two', '}']))
    assert [(comment['start_line'], comment['end_line']) for comment in comments] == [(2, 2), (3, 3)]


def test_exact_revision_file_line_module_and_content_hash(sandbox):
    target = sandbox['paths'][0]
    source = 'package com.acme.core;\nclass A {\n  // TODO keep provenance\n}\n'
    commit = add_revision(sandbox, {target: source})
    mapper = mapper_for(sandbox, commit)
    snapshot = satd.build_snapshot(
        sandbox['repo'], commit, 'sample', mapper,
        snapshot_time_utc='2020-01-09T00:00:00Z')

    assert snapshot['repository_id'] == 'sample'
    assert snapshot['commit_sha'] == commit
    assert snapshot['snapshot_status'] == 'OBSERVED'
    candidate, = snapshot['candidates']
    assert candidate['commit_sha'] == commit
    assert candidate['file_path'] == target
    assert candidate['module_id'] == mapper.module_of(target)
    assert (candidate['start_line'], candidate['end_line']) == (3, 3)
    assert candidate['evidence_status'] == 'CANDIDATE'
    assert candidate['rule_ids'] == ['TODO']
    assert len(snapshot['comments']) == 1
    assert snapshot['comments'][0]['satd_label'] == 'SATD'
    file_record = next(item for item in snapshot['file_records'] if item['file_path'] == target)
    assert file_record['source_sha256'] == hashlib.sha256(source.encode()).hexdigest()
    assert satd.verify_snapshot_record(snapshot)
    schema = read_json(SATD_DIR / 'snapshot.schema.json')
    assert snapshot['extractor_version'] == schema['properties']['extractor_version']['const']
    assert set(snapshot) == set(schema['required']) == set(schema['properties'])
    assert set(candidate) == set(schema['$defs']['candidate']['required'])
    assert snapshot['provenance']['historical_online_availability'] == 'NOT_CLAIMED'
    assert snapshot['adapter_status'] == 'NOT_CONFIGURED'
    assert candidate['model_candidate'] is None
    assert not {'probability', 'effort_minutes'} & set(candidate)


def test_complete_empty_scan_is_observed_zero(sandbox):
    target = sandbox['paths'][0]
    commit = add_revision(sandbox, {target: 'package com.acme.core;\nclass A { String s = "TODO"; }\n'})
    mapper = mapper_for(sandbox, commit)
    snapshot = satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper,
                                   snapshot_time_utc='2020-01-09T00:00:00Z')
    module_id = mapper.module_of(target)
    assert snapshot['candidates'] == []
    assert snapshot['module_aggregates'][module_id] == {
        'status': 'OBSERVED', 'comment_count': 0, 'rule_candidate_count': 0,
        'rule_candidate_file_count': 0, 'satd_count': 0, 'not_satd_count': 0,
        'abstained_count': 0,
    }


def test_every_comment_is_classified_by_baseline(sandbox):
    target = sandbox['paths'][0]
    commit = add_revision(sandbox, {
        target: 'package com.acme.core;\nclass A {\n'
                '  // TODO refactor this\n'
                '  // This approach will not scale\n}\n'
    })
    snapshot = satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper_for(sandbox, commit),
                                   snapshot_time_utc='2020-01-09T00:00:00Z')
    assert [comment['satd_label'] for comment in snapshot['comments']] == ['SATD', 'NOT_SATD']
    assert len(snapshot['candidates']) == 1
    aggregate = snapshot['module_aggregates'][mapper_for(sandbox, commit).module_of(target)]
    assert aggregate['comment_count'] == 2
    assert aggregate['satd_count'] == 1
    assert aggregate['not_satd_count'] == 1


def test_comment_disappearance_is_not_repayment_or_closure(sandbox):
    target = sandbox['paths'][0]
    first_commit = add_revision(sandbox, {target: 'package com.acme.core;\nclass A { // TODO remove later\n}\n'})
    first_mapper = mapper_for(sandbox, first_commit)
    first = satd.build_snapshot(sandbox['repo'], first_commit, 'sample', first_mapper,
                                snapshot_time_utc='2020-01-09T00:00:00Z')
    second_commit = add_revision(sandbox, {target: 'package com.acme.core;\nclass A {}\n'})
    second_mapper = mapper_for(sandbox, second_commit)
    second = satd.build_snapshot(sandbox['repo'], second_commit, 'sample', second_mapper,
                                 snapshot_time_utc='2020-01-16T00:00:00Z')

    assert first['candidates'][0]['file_path'] == second['file_records'][0]['file_path']
    assert second['commit_sha'] != first['commit_sha']
    assert second['candidates'] == []
    module_id = second_mapper.module_of(target)
    assert second['module_aggregates'][module_id]['status'] == 'OBSERVED'
    assert second['module_aggregates'][module_id]['rule_candidate_count'] == 0
    assert not any('repayment' in key.lower() or 'closure' in key.lower() or 'debt_minutes' in key.lower()
                   for key in second)


def test_failed_extraction_is_unavailable_not_zero(sandbox):
    target = sandbox['paths'][0]
    commit = add_revision(sandbox, {target: b'package com.acme.core;\nclass A {\n\xff\n}\n'})
    mapper = modules.ModuleMapper({'strategy': 'package', 'package_base': 'com.acme', 'extra_depth': 1})
    snapshot = satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper,
                                   snapshot_time_utc='2020-01-09T00:00:00Z')
    module_id = mapper.module_of(target)
    assert snapshot['snapshot_status'] == 'UNAVAILABLE'
    assert snapshot['extraction_failures'] == [{
        'file_path': target, 'module_id': module_id, 'failure_code': 'DECODE_ERROR',
    }]
    assert snapshot['module_aggregates'][module_id] == {
        'status': 'UNAVAILABLE', 'comment_count': None, 'rule_candidate_count': None,
        'rule_candidate_file_count': None, 'satd_count': None,
        'not_satd_count': None, 'abstained_count': None,
    }


def test_snapshot_rejects_wrong_inventory_commit_and_non_utc_time(sandbox):
    target = sandbox['paths'][0]
    commit = add_revision(sandbox, {target: 'package com.acme.core;\nclass A {}\n'})
    mapper = mapper_for(sandbox, commit)
    paths = [path for path in modules.list_files(sandbox['repo'], commit)
             if modules.is_production_file(path)]
    expected = []
    for path in paths:
        content = sandbox['git']('show', f'{commit}:{path}').encode()
        expected.append({'path': path, 'sha256': hashlib.sha256(content).hexdigest()})
    expected[0]['sha256'] = '0' * 64
    with pytest.raises(satd.SnapshotIdentityError, match='checksum'):
        satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper,
                            expected_inventory=expected,
                            snapshot_time_utc='2020-01-09T00:00:00Z')
    with pytest.raises(satd.SnapshotIdentityError, match='UTC'):
        satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper,
                            snapshot_time_utc='2020-01-09T00:00:00')
    with pytest.raises(satd.SnapshotIdentityError, match='full Git object ID'):
        satd.build_snapshot(sandbox['repo'], commit[:8], 'sample', mapper,
                            snapshot_time_utc='2020-01-09T00:00:00Z')
    with pytest.raises(satd.SnapshotIdentityError, match='after the snapshot cutoff'):
        satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper,
                            snapshot_time_utc='2020-01-01T00:00:00Z')


def test_historical_extraction_does_not_read_current_comments_or_excluded_files(sandbox):
    target = sandbox['paths'][0]
    mapper = mapper_for(sandbox, sandbox['commit'])
    ignored = 'src/test/java/Test.java'
    future = add_revision(sandbox, {
        target: 'package com.acme.core;\nclass A { // TODO future only\n}\n',
        ignored: '// FIXME not production\nclass Test {}\n',
    })
    historical = satd.build_snapshot(sandbox['repo'], sandbox['commit'], 'sample', mapper,
                                     snapshot_time_utc='2020-01-09T00:00:00Z')
    current = satd.build_snapshot(sandbox['repo'], future, 'sample', mapper_for(sandbox, future),
                                  snapshot_time_utc='2020-01-16T00:00:00Z')
    assert historical['candidates'] == []
    assert len(current['candidates']) == 1
    assert ignored not in {record['file_path'] for record in current['file_records']}
    assert historical['commit_sha'] == sandbox['commit'] != future


def test_standalone_cli_publishes_immutable_snapshot(sandbox, tmp_path):
    decision = modules.detect_strategy(sandbox['repo'], sandbox['commit'])
    strategy_path, output_path = tmp_path / 'strategy.json', tmp_path / 'snapshot.json'
    write_json(strategy_path, decision)
    args = ['--repo', str(sandbox['repo']), '--commit', sandbox['commit'],
            '--repository-id', 'sample', '--module-strategy', str(strategy_path),
            '--snapshot-time-utc', '2020-01-09T00:00:00Z', '--output', str(output_path)]
    assert satd.main(args) == 0
    original = output_path.read_bytes()
    with pytest.raises(FileExistsError):
        satd.main(args)
    assert output_path.read_bytes() == original


def test_snapshot_hash_detects_mutation_and_model_adapter_is_not_probability(sandbox):
    class Adapter(satd.ModelAdapter):
        version = 'fixture-v1'

        def annotate(self, comment):
            return True

    target = sandbox['paths'][0]
    commit = add_revision(sandbox, {target: 'package com.acme.core;\nclass A { // TODO marker\n}\n'})
    snapshot = satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper_for(sandbox, commit),
                                   snapshot_time_utc='2020-01-09T00:00:00Z', adapter=Adapter())
    assert snapshot['adapter_status'] == 'CONFIGURED'
    assert snapshot['candidates'][0]['model_candidate'] is True
    altered = dict(snapshot, source_tree_oid='f' * 40)
    with pytest.raises(satd.SnapshotIdentityError, match='hash or identity mismatch'):
        satd.verify_snapshot_record(altered)

    with pytest.raises(TypeError, match='bool'):
        satd._comment_candidate('r', 'a' * 40, 'A.java', 'm',
                                {'start_line': 1, 'end_line': 1, 'text': '// nothing'},
                                adapter=type('Bad', (), {'annotate': lambda self, item: 0.9})())


def test_model_only_candidates_do_not_enter_rule_feature_counts(sandbox):
    class Adapter(satd.ModelAdapter):
        version = 'fixture-v1'

        def annotate(self, comment):
            return True

    target = sandbox['paths'][0]
    commit = add_revision(sandbox, {target: 'package com.acme.core;\nclass A { // ordinary comment\n}\n'})
    mapper = mapper_for(sandbox, commit)
    snapshot = satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper,
                                   snapshot_time_utc='2020-01-09T00:00:00Z', adapter=Adapter())
    candidate, = snapshot['candidates']
    assert candidate['evidence_status'] == 'CANDIDATE' and candidate['rule_ids'] == []
    assert candidate['model_adapter_version'] == 'fixture-v1'
    assert snapshot['module_aggregates'][mapper.module_of(target)]['rule_candidate_count'] == 0


@pytest.mark.parametrize('model_result', [None, False, True])
def test_adapter_cannot_suppress_independent_rule_evidence(sandbox, model_result):
    class Adapter(satd.ModelAdapter):
        version = 'fixture-v1'

        def annotate(self, comment):
            return model_result

    target = sandbox['paths'][0]
    commit = add_revision(sandbox, {target: 'package com.acme.core;\nclass A {\n'
                                   ' // TODO keep rule evidence\n // ordinary comment\n}\n'})
    mapper = mapper_for(sandbox, commit)
    baseline = satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper,
                                   snapshot_time_utc='2020-01-09T00:00:00Z')
    snapshot = satd.build_snapshot(sandbox['repo'], commit, 'sample', mapper,
                                   snapshot_time_utc='2020-01-09T00:00:00Z', adapter=Adapter())
    aggregate = snapshot['module_aggregates'][mapper.module_of(target)]
    assert aggregate['rule_candidate_count'] == aggregate['rule_candidate_file_count'] == 1
    assert aggregate['rule_candidate_count'] == baseline['module_aggregates'][mapper.module_of(target)]['rule_candidate_count']
    assert aggregate['abstained_count'] == (2 if model_result is None else 0)
    candidate = next(c for c in snapshot['candidates'] if c['rule_ids'])
    assert candidate['rule_ids'] == ['TODO']
    assert candidate['model_candidate'] is model_result
    assert candidate['classification_status'] == 'CANDIDATE'
    assert snapshot['comments'][0]['satd_label'] == 'SATD'
    assert snapshot['comments'][1]['satd_label'] == ('ABSTAINED' if model_result is None else 'SATD' if model_result else 'NOT_SATD')
    assert satd.verify_snapshot_record(snapshot)
    schema = read_json(SATD_DIR / 'snapshot.schema.json')
    assert set(snapshot) == set(schema['required'])
    for item in snapshot['candidates']:
        definition = schema['$defs']['candidate']
        assert set(item) == set(definition['required'])
        assert item['classification_status'] == definition['properties']['classification_status']['const']
    for item in snapshot['comments']:
        definition = schema['$defs']['comment']
        assert set(item) == set(definition['required'])
        assert item['satd_label'] in definition['properties']['satd_label']['enum']
