import json
import math
import pytest
from app.satd_removal import predict_batch, TextRequest

PROVENANCE = dict(model_id='SYNTHETIC_ENGINEERING_ONLY', artifact_sha256='a'*64,
                  training_data='tiny fictional test rows', admission='NOT_PRODUCTION_ADMITTED')
INPUTS = [dict(row_id='b'*64, text='TODO simplify this code')]


def test_not_configured_and_outcome_rejection():
    assert predict_batch(INPUTS)['status'] == 'NOT_CONFIGURED'
    for key in ('event_by_30', 'removal_date', 'score', 'partition'):
        assert predict_batch([{**INPUTS[0], key: 0}])['status'] == 'INVALID_INPUT'
    assert predict_batch([INPUTS[0], INPUTS[0]])['status'] == 'INVALID_INPUT'
    assert predict_batch(None)['status'] == 'INVALID_INPUT'


def test_original_algorithm_with_tiny_synthetic_fit():
    from app.satd_removal.model import RemovalModel
    requests = [TextRequest(str(i)*64, text) for i, text in enumerate(
        ['todo simplify branch', 'todo improve test', 'todo fix loop', 'todo cleanup names'], 1)]
    model = RemovalModel().fit(requests, [[0,0,0], [0,0,1], [0,1,1], [1,1,1]], c=1.)
    output = predict_batch(INPUTS, model, PROVENANCE)
    assert output['status'] == 'AVAILABLE'
    p = list(output['predictions'][0]['probabilities_by_day'].values())
    assert 0 <= p[0] <= p[1] <= p[2] <= 1
    assert output['target'] == 'satd_comment_disappearance'
    assert 'not verified repayment' in output['semantics']
    json.dumps(output, allow_nan=False)


@pytest.mark.parametrize('values', [[.8,.1,.9], [0,math.nan,1], [0,1,2]])
def test_invalid_model_probabilities_are_unavailable(values):
    class BadModel:
        def predict(self, requests):
            return [dict(row_id=r.row_id, task='comment_removal_risk', unit='probability',
                         values=values, interval_hazards=[.1,.2,.3]) for r in requests]
    assert predict_batch(INPUTS, BadModel(), PROVENANCE)['status'] == 'UNAVAILABLE'


def test_model_provenance_required_before_prediction():
    class Never:
        def predict(self, requests):
            raise AssertionError('must not execute')
    assert predict_batch(INPUTS, Never())['status'] == 'INVALID_INPUT'
    assert predict_batch(INPUTS, Never(), {'bad': math.nan})['status'] == 'INVALID_INPUT'
