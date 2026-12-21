import json
import sys
from pathlib import Path

import pytest
import build_module_mart as mart
import config
import scan_weekly_snapshots
import sonar_evidence
from contracts import read_csv, read_json, sha256, write_csv, write_json
from run_all_repos import verify_generation


def collect_revision(sandbox, monkeypatch, source):
    sandbox['git']('checkout', '-b', 'satd-main', sandbox['commit'])
    target = sandbox['paths'][0]
    source_path = sandbox['repo'] / target
    source_path.write_text(source, encoding='utf-8')
    sandbox['git']('add', '.')
    sandbox['git']('commit', '-m', 'SATD integration fixture', date='2020-01-02T00:00:00Z')
    commit = sandbox['git']('rev-parse', 'HEAD')
    sandbox['git']('commit', '--allow-empty', '-m', 'calendar cap', date='2023-01-01T00:00:00Z')
    sandbox['commit'] = commit
    sandbox['revision'] = commit

    def collect(label='week_01'):
        scan_weekly_snapshots.scan_snapshot(commit, label, client_factory=sandbox['client'])
        return sonar_evidence.collect_snapshot(label, client_factory=sandbox['client'])

    sandbox['collect'] = collect
    return target, commit


def prepare(sandbox, weeks):
    sandbox['collect']()
    for week in range(2, weeks + 1):
        scan_weekly_snapshots.fill_week_from('week_01', f'week_{week:02d}')


def build(monkeypatch, weeks):
    monkeypatch.setattr(sys, 'argv', ['build_module_mart.py', '2020-01-02', 'satd-main', str(weeks)])
    mart.main()


def test_weekly_satd_evidence_is_hashed_past_only_and_separate_from_td(sandbox, monkeypatch):
    target, _ = collect_revision(
        sandbox, monkeypatch,
        'package com.acme.core;\nclass A {\n  // TODO admitted technical debt\n}\n')
    sandbox['issues'] = [{
        'key': 'analyzer-issue-1', 'component': config.PROJECT_KEY + ':' + target,
        'status': 'OPEN', 'type': 'BUG', 'severity': 'MAJOR', 'rule': 'java:S1',
        'effort': '1h',
    }]
    prepare(sandbox, 39)
    build(monkeypatch, 39)

    manifest = read_json('satd_snapshot_manifest.json')
    assert manifest['snapshot_count'] == 39
    evidence_lines = Path('satd_snapshots.jsonl').read_text(encoding='utf-8').splitlines()
    assert len(evidence_lines) == 39
    snapshots = [json.loads(line) for line in evidence_lines]
    first = snapshots[0]
    candidate, = first['candidates']
    assert candidate['commit_sha'] == first['commit_sha']
    assert candidate['file_path'] == target and candidate['start_line'] == 3
    assert first['snapshot_time_utc'] == '2020-01-09T00:00:00Z'

    _, weekly = read_csv('module_weekly_state.csv')
    first_week = next(row for row in weekly if row['week'] == 'week_01')
    assert first_week['satd_status_t0'] == 'OBSERVED'
    assert first_week['satd_candidate_count_t0'] == '1'
    assert first_week['satd_analyzer_overlap_candidate_count_t0'] == '1'
    assert first_week['technical_debt_minutes_t0'] == '60.0'
    links = [json.loads(line) for line in Path('satd_analyzer_links.jsonl').read_text().splitlines()]
    assert links[0]['relation'] == 'REVIEW_LINK_ONLY'
    assert links[0]['candidate_id'] == candidate['candidate_id']
    assert links[0]['analyzer_issue_keys'] == ['analyzer-issue-1']

    _, mart_rows = read_csv('module_td_mart.csv')
    origin = next(row for row in mart_rows if row['week'] == 'week_27')
    assert origin['satd_candidate_count_t0'] == '1'
    assert origin['satd_status_t0'] == 'OBSERVED'
    assert origin['TD_3w'] == '60.0'
    generation = verify_generation(sandbox['work'])
    assert generation['status'] == 'COMPLETE'
    assert {'satd_snapshots.jsonl', 'satd_snapshot_manifest.json',
            'satd_analyzer_links.jsonl'} <= set(generation['outputs'])


def test_failed_satd_extraction_is_unavailable_without_changing_analyzer_values(sandbox, monkeypatch):
    target, _ = collect_revision(sandbox, monkeypatch,
                                 'package com.acme.core;\nclass A {\n  /* TODO never closed\n}\n')
    sandbox['issues'] = []
    prepare(sandbox, 2)
    build(monkeypatch, 2)

    _, weekly = read_csv('module_weekly_state.csv')
    row = next(item for item in weekly if item['week'] == 'week_01')
    assert row['satd_status_t0'] == 'UNAVAILABLE'
    assert row['satd_candidate_count_t0'] == ''
    assert row['satd_candidate_file_count_t0'] == ''
    assert row['satd_analyzer_overlap_candidate_count_t0'] == ''
    assert row['technical_debt_minutes_t0'] == '0.0'
    snapshot = json.loads(Path('satd_snapshots.jsonl').read_text().splitlines()[0])
    assert snapshot['extraction_failures'][0]['file_path'] == target
    assert snapshot['module_aggregates'][row['module_id']]['rule_candidate_count'] is None
    assert verify_generation(sandbox['work'])['status'] == 'COMPLETE'


def test_complete_empty_weekly_satd_is_observed_zero(sandbox, monkeypatch):
    # Use the fixture's original branch: no rule candidates in either file.
    prepare(sandbox, 2)
    monkeypatch.setattr(sys, 'argv', ['build_module_mart.py', '2020-01-02', 'main', '2'])
    mart.main()
    rows = read_csv('module_weekly_state.csv')[1]
    assert all(row['satd_status_t0'] == 'OBSERVED' for row in rows)
    assert all(row['satd_candidate_count_t0'] == '0' for row in rows)
    assert all(row['satd_candidate_file_count_t0'] == '0' for row in rows)
    assert Path('satd_analyzer_links.jsonl').read_text() == ''
    assert verify_generation(sandbox['work'])['status'] == 'COMPLETE'


@pytest.mark.parametrize('defect', ['modified_evidence', 'wrong_revision', 'wrong_count', 'future_time'])
def test_generation_rejects_satd_hash_or_join_mismatch(sandbox, monkeypatch, defect):
    collect_revision(sandbox, monkeypatch, 'package com.acme.core;\nclass A { // TODO evidence\n}\n')
    prepare(sandbox, 2)
    build(monkeypatch, 2)
    generation = read_json('module_generation.json')
    if defect == 'modified_evidence':
        path = Path('satd_snapshots.jsonl')
        path.write_text(path.read_text().replace('TODO evidence', 'FIXME modified'))
    else:
        header, rows = read_csv('module_weekly_state.csv')
        if defect == 'wrong_revision':
            rows[0]['commit_hash_t0'] = 'f' * 40
        elif defect == 'wrong_count':
            rows[0]['satd_candidate_count_t0'] = '0'
        else:
            rows[0]['week_end_utc'] = '2030-01-01T00:00:00Z'
        write_csv('module_weekly_state.csv', rows, header)
        generation['outputs']['module_weekly_state.csv'] = sha256('module_weekly_state.csv')
        write_json('module_generation.json', generation)
    with pytest.raises(ValueError):
        verify_generation(sandbox['work'])


def test_failed_rebuild_preserves_published_satd_evidence(sandbox, monkeypatch):
    collect_revision(sandbox, monkeypatch, 'package com.acme.core;\nclass A { // TODO retained\n}\n')
    prepare(sandbox, 2)
    build(monkeypatch, 2)
    artifacts = ['satd_snapshots.jsonl', 'satd_snapshot_manifest.json', 'satd_analyzer_links.jsonl']
    previous = {name: Path(name).read_bytes() for name in artifacts}
    old_generation = read_json('module_generation.json')['generation']
    Path('data/issues_week_02.json').write_text('[{}]')
    with pytest.raises(ValueError):
        build(monkeypatch, 2)
    assert read_json('module_generation.json')['status'] == 'FAILED'
    for name in artifacts:
        assert Path(name).read_bytes() == previous[name]
        assert (Path('.generations') / old_generation / name).read_bytes() == previous[name]
