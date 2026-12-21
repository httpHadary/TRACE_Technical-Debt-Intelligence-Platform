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
