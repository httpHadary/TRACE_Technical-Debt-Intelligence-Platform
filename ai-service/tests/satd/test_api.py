from app.satd import api as satd_api
from app.satd.api import CodeBERTAdapter, classify_comments, load_predictor
import pytest


def test_adapter_uses_canonical_record_and_reuses_predictor():
    class Predictor:
        calls = 0

        def classify(self, text):
            self.calls += 1
            return dict(is_satd=True, category='DESIGN', score=.8)
    predictor = Predictor()
    adapter = CodeBERTAdapter(predictor, repository_id='repo', commit_sha='a' * 40, version='fixture-v1')
    comment = dict(text='TODO', file_path='A.java', start_line=1, end_line=1)
    assert adapter.annotate(comment) is True
    assert adapter.annotate(comment) is True
    assert predictor.calls == 2
    assert adapter.evidence[0]['classification']['score_type'] == 'uncalibrated_model_score'
    assert adapter.evidence[0]['remediation_minutes'] is None


def test_local_path_rejected_without_loading_or_download(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_predictor(tmp_path / 'absent')
    result = classify_comments([], repository_id='r', commit_sha='a' * 40, model_path=tmp_path / 'absent')
    assert result['status'] == 'UNAVAILABLE'


def test_nonfinite_injected_predictor_output_is_explicit_failure():
    class BadPredictor:
        def classify(self, text):
            return dict(is_satd=True, category='DESIGN', score=float('nan'))
    result = classify_comments([dict(text='TODO')], repository_id='r', commit_sha='a' * 40,
                               predictor=BadPredictor())
    assert result['status'] == 'UNAVAILABLE'
    assert result['evidence'] == [] and result['errors'][0]['code'] == 'COMMENT_INFERENCE_FAILED'


def test_classify_repository_snapshot_uses_huggingface_when_no_local_path(sandbox, monkeypatch):
    target = sandbox['repo'] / sandbox['paths'][0]
    target.write_text('package com.acme.core;\nclass A {\n  // TODO refactor this\n}\n')
    sandbox['git']('add', '.')
    sandbox['git']('commit', '-m', 'add comment', date='2023-01-02T00:00:00Z')
    commit = sandbox['git']('rev-parse', 'HEAD')

    calls = []

    class FakePredictor:
        model_source = 'huggingface:test/model'

        def classify(self, text):
            return dict(is_satd=True, category='DESIGN', score=0.9)

    def fake_hf_loader(*, model_id, subfolder, revision):
        calls.append((model_id, subfolder, revision))
        return FakePredictor()

    monkeypatch.setattr(satd_api, 'load_huggingface_predictor', fake_hf_loader)
    result = satd_api.classify_repository_snapshot(
        sandbox['repo'], repository_id='1', commit_sha=commit,
        snapshot_time_utc='2023-01-09T00:00:00Z',
        model_version='codebert-satd-multiclass-v1',
        hf_model_id='ahmedamirahmed/codebert-satd-multiclass',
        hf_subfolder='codebert_cppsatd_multiclass',
        hf_revision='deadbeef',
    )
    assert calls == [('ahmedamirahmed/codebert-satd-multiclass', 'codebert_cppsatd_multiclass', 'deadbeef')]
    assert result['status'] == 'AVAILABLE'
    assert result['model_source'] == 'huggingface:test/model'
    assert len(result['evidence']) == 1


def test_classify_repository_snapshot_requires_local_or_hf_source(sandbox):
    result = satd_api.classify_repository_snapshot(
        sandbox['repo'], repository_id='1', commit_sha=sandbox['commit'],
        snapshot_time_utc='2023-01-09T00:00:00Z',
        model_version='codebert-satd-multiclass-v1',
    )
    assert result['status'] == 'NOT_CONFIGURED'
    assert result['reason'] == 'LOCAL_MODEL_OR_HF_MODEL_ID_REQUIRED'


def test_detect_satd_prefers_complete_local_else_falls_back_to_hf(tmp_path, monkeypatch):
    from app.orchestration.orchestrator import nodes

    repo_root = tmp_path / '1' / 'work' / 'owner_repo-main'
    (repo_root / '.git').mkdir(parents=True)
    monkeypatch.setenv('TRACE_DATA_ROOT', str(tmp_path))
    monkeypatch.setattr(nodes, '_commit_time', lambda *_: '2026-01-01T00:00:00Z')
    monkeypatch.setattr(nodes, 'stage_started', lambda *_: None)
    monkeypatch.setattr(nodes, 'stage_completed', lambda *_: None)
    skipped = []
    monkeypatch.setattr(nodes, 'stage_skipped', lambda *args: skipped.append(args))
    monkeypatch.setattr(nodes, 'persist_satd', lambda *args: 0)

    captured = []
    monkeypatch.setattr(
        satd_api, 'classify_repository_snapshot',
        lambda *args, **kwargs: captured.append(kwargs) or {'status': 'AVAILABLE', 'evidence': []},
    )

    state = {'trigger': {
        'analysisId': 1, 'repositoryId': 1, 'repository': 'owner/repo',
        'branch': 'main', 'commitSha': 'a' * 40,
    }}

    # Incomplete local directory (missing tokenizer_config.json) falls back to HF.
    partial_dir = tmp_path / 'partial-model'
    partial_dir.mkdir()
    (partial_dir / 'config.json').write_text('{}')
    (partial_dir / 'model.safetensors').write_bytes(b'x')
    monkeypatch.setenv('SATD_MODEL_PATH', str(partial_dir))
    monkeypatch.setenv('SATD_HF_MODEL_ID', 'ahmedamirahmed/codebert-satd-multiclass')
    monkeypatch.setenv('SATD_HF_SUBFOLDER', 'codebert_cppsatd_multiclass')
    monkeypatch.setenv('SATD_HF_REVISION', '')

    res = nodes.detect_satd(state)
    assert res['satd']['status'] == 'AVAILABLE'
    assert captured[-1]['model_path'] is None
    assert captured[-1]['hf_model_id'] == 'ahmedamirahmed/codebert-satd-multiclass'
    assert captured[-1]['hf_subfolder'] == 'codebert_cppsatd_multiclass'
    assert captured[-1]['hf_revision'] is None

    # Complete local directory takes precedence over HF.
    (partial_dir / 'tokenizer_config.json').write_text('{}')
    nodes.detect_satd(state)
    assert captured[-1]['model_path'] == str(partial_dir)
    assert captured[-1]['hf_model_id'] is None

    # Empty local path + empty HF model id skips cleanly.
    monkeypatch.setenv('SATD_MODEL_PATH', str(tmp_path / 'absent'))
    monkeypatch.setenv('SATD_HF_MODEL_ID', '')
    res = nodes.detect_satd(state)
    assert res['satd']['status'] == 'NOT_CONFIGURED'
    assert len(skipped) == 1


def test_classify_repository_snapshot_handles_non_utf8_without_crashing(sandbox, monkeypatch):
    bad = sandbox['repo'] / sandbox['paths'][0]
    bad.write_bytes(b'package com.acme.core;\n/* \xa9 copyright */\nclass A {}\n')
    good = sandbox['repo'] / sandbox['paths'][1]
    good.write_text('package com.acme.util;\nclass B {\n  // TODO keep going\n}\n', encoding='utf-8')
    sandbox['git']('add', '.')
    sandbox['git']('commit', '-m', 'latin1 file', date='2023-01-02T00:00:00Z')
    commit = sandbox['git']('rev-parse', 'HEAD')

    class FakePredictor:
        model_source = 'huggingface:test/model'

        def classify(self, text):
            return dict(is_satd=True, category='DESIGN', score=0.9)

    hf_calls = []
    monkeypatch.setattr(
        satd_api, 'load_huggingface_predictor',
        lambda **kw: (hf_calls.append(kw) or FakePredictor()),
    )
    result = satd_api.classify_repository_snapshot(
        sandbox['repo'], repository_id='1', commit_sha=commit,
        snapshot_time_utc='2023-01-09T00:00:00Z',
        model_version='codebert-satd-multiclass-v1',
        hf_model_id='ahmedamirahmed/codebert-satd-multiclass',
    )
    assert result['status'] == 'PARTIAL'
    assert result['errors'] == [{'code': 'EXTRACTION_UNAVAILABLE', 'failed_files': 1}]
    assert result['comments_analyzed'] == 1
    assert len(result['evidence']) == 1
    assert result['evidence'][0]['file_path'] == sandbox['paths'][1]
    assert len(hf_calls) == 1


def test_classify_repository_snapshot_unavailable_when_only_failed_files(sandbox, monkeypatch):
    bad = sandbox['repo'] / sandbox['paths'][0]
    bad.write_bytes(b'package com.acme.core;\n/* \xa9 copyright */\nclass A {}\n')
    good = sandbox['repo'] / sandbox['paths'][1]
    good.write_text('package com.acme.util;\nclass B {}\n', encoding='utf-8')
    sandbox['git']('add', '.')
    sandbox['git']('commit', '-m', 'no valid comments', date='2023-01-02T00:00:00Z')
    commit = sandbox['git']('rev-parse', 'HEAD')

    hf_calls = []
    monkeypatch.setattr(satd_api, 'load_huggingface_predictor', lambda **kw: hf_calls.append(kw))
    result = satd_api.classify_repository_snapshot(
        sandbox['repo'], repository_id='1', commit_sha=commit,
        snapshot_time_utc='2023-01-09T00:00:00Z',
        model_version='codebert-satd-multiclass-v1',
        hf_model_id='ahmedamirahmed/codebert-satd-multiclass',
    )
    assert result['status'] == 'UNAVAILABLE'
    assert result['errors'] == [{'code': 'EXTRACTION_UNAVAILABLE', 'failed_files': 1}]
    assert result['comments_analyzed'] == 0
    assert hf_calls == []


def test_detect_satd_skips_gracefully_on_unavailable_and_partial(tmp_path, monkeypatch):
    from app.orchestration.orchestrator import nodes

    repo_root = tmp_path / '1' / 'work' / 'owner_repo-main'
    (repo_root / '.git').mkdir(parents=True)
    monkeypatch.setenv('TRACE_DATA_ROOT', str(tmp_path))
    monkeypatch.setenv('SATD_MODEL_PATH', str(tmp_path / 'absent'))
    monkeypatch.setenv('SATD_HF_MODEL_ID', 'ahmedamirahmed/codebert-satd-multiclass')
    monkeypatch.setattr(nodes, '_commit_time', lambda *_: '2026-01-01T00:00:00Z')
    monkeypatch.setattr(nodes, 'stage_started', lambda *_: None)
    monkeypatch.setattr(nodes, 'stage_completed', lambda *_: (_ for _ in ()).throw(AssertionError('should skip')))
    failed = []
    skipped = []
    persisted = []
    monkeypatch.setattr(nodes, 'stage_failed', lambda *args: failed.append(args))
    monkeypatch.setattr(nodes, 'stage_skipped', lambda *args: skipped.append(args))
    monkeypatch.setattr(nodes, 'persist_satd', lambda *args: (persisted.append(args[2]) or len(args[2])))

    state = {'trigger': {
        'analysisId': 1, 'repositoryId': 1, 'repository': 'owner/repo',
        'branch': 'main', 'commitSha': 'a' * 40,
    }}

    # UNAVAILABLE from extraction failure -> SKIPPED, no persist, no stage_failed.
    monkeypatch.setattr(
        satd_api, 'classify_repository_snapshot',
        lambda *args, **kwargs: {
            'status': 'UNAVAILABLE', 'evidence': [],
            'errors': [{'code': 'EXTRACTION_UNAVAILABLE', 'failed_files': 1}],
        },
    )
    res = nodes.detect_satd(state)
    assert res['satd']['persistedComments'] == 0
    assert failed == [] and persisted == []
    assert 'EXTRACTION_UNAVAILABLE: 1 file(s) failed' in skipped[-1][2]

    # UNAVAILABLE from model load failure -> SKIPPED, no persist, no stage_failed.
    monkeypatch.setattr(
        satd_api, 'classify_repository_snapshot',
        lambda *args, **kwargs: {
            'status': 'UNAVAILABLE', 'evidence': [],
            'errors': [{'code': 'MODEL_LOAD_FAILED', 'type': 'OSError'}],
        },
    )
    res = nodes.detect_satd(state)
    assert res['satd']['persistedComments'] == 0
    assert failed == [] and persisted == []
    assert 'MODEL_LOAD_FAILED: OSError' in skipped[-1][2]

    # PARTIAL from comment error -> persists valid comments, marks SKIPPED, no stage_failed.
    good_record = {'classification': {'label': 'SATD', 'category': 'DESIGN', 'score': 0.9}}
    monkeypatch.setattr(
        satd_api, 'classify_repository_snapshot',
        lambda *args, **kwargs: {
            'status': 'PARTIAL', 'evidence': [good_record],
            'errors': [{'code': 'COMMENT_INFERENCE_FAILED', 'index': 1, 'type': 'RuntimeError'}],
        },
    )
    res = nodes.detect_satd(state)
    assert res['satd']['persistedComments'] == 1
    assert failed == [] and len(persisted) == 1
    assert 'COMMENT_INFERENCE_FAILED: RuntimeError' in skipped[-1][2]
