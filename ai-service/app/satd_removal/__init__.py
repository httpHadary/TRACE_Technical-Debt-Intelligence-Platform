"""Explicitly injected SATD comment-disappearance prediction boundary."""
import math
import json
from .contracts import TextRequest

SOURCE = {
    'algorithm': 'TFIDF_1_2GRAM_CONDITIONAL_LOGISTIC_HAZARDS',
    'source': 'TechDebt360-MVP/kaggle_auxiliary/td360_aux/models.py:37-83',
    'models_sha256': '36a4aa3040be1e0045bdbf39587b5a3f1ad68c4b9a46ae74e221039dc45c591b',
    'contracts_sha256': '230777a57327538c943fe8c7e036dfd064220169276a4b1f713ee5fd5965e8ed',
}


def predict_batch(inputs, fitted_model=None, model_provenance=None):
    """JSON input [{row_id, text}], no disk loading and no default model.

    An injected model is a trusted in-process dependency. Provenance is supplied
    by its owner, not evidence of admission granted by this adapter.
    """
    try:
        json.dumps(model_provenance, allow_nan=False)
    except (ValueError, TypeError, OverflowError):
        return dict(status='INVALID_INPUT', reason='JSON_MODEL_PROVENANCE_REQUIRED', predictions=[])
    base = dict(target='satd_comment_disappearance', horizons_days=[30, 60, 90],
                unit='probability', semantics='comment disappearance, not verified repayment',
                provenance=dict(source=SOURCE, fitted_model=model_provenance), predictions=[])
    try:
        if not isinstance(inputs, list) or len(inputs) > 2000:
            raise ValueError('Bounded list of text requests required (max 2000)')
        requests = [TextRequest.from_dict(item) for item in inputs]
        if len({r.row_id for r in requests}) != len(requests):
            raise ValueError('Duplicate row identity')
    except (ValueError, TypeError) as exc:
        return dict(base, status='INVALID_INPUT', reason=str(exc))
    if fitted_model is None:
        return dict(base, status='NOT_CONFIGURED', reason='NO_ADMITTED_FITTED_MODEL_INJECTED')
    if (not isinstance(model_provenance, dict) or
            any(not isinstance(model_provenance.get(k), str) or not model_provenance[k].strip()
                for k in ('model_id', 'artifact_sha256', 'training_data', 'admission'))):
        return dict(base, status='INVALID_INPUT', reason='EXPLICIT_FITTED_MODEL_PROVENANCE_REQUIRED')
    import re
    if not re.fullmatch('[0-9a-f]{64}', model_provenance['artifact_sha256']):
        return dict(base, status='INVALID_INPUT', reason='CANONICAL_ARTIFACT_SHA256_REQUIRED')
    try:
        rows = fitted_model.predict(requests) if requests else []
        if not isinstance(rows, list) or len(rows) != len(requests):
            raise ValueError('Model output cardinality mismatch')
        result = []
        for request, row in zip(requests, rows):
            if not isinstance(row, dict) or row.get('row_id') != request.row_id:
                raise ValueError('Model output identity mismatch')
            if row.get('task') != 'comment_removal_risk' or row.get('unit') != 'probability':
                raise ValueError('Model output target/unit mismatch')
            p, q = row.get('values'), row.get('interval_hazards')
            for values in (p, q):
                if not isinstance(values, list) or len(values) != 3 or any(
                        type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1 for v in values):
                    raise ValueError('Three finite probabilities required')
            if p != sorted(p):
                raise ValueError('Nonmonotone cumulative probabilities; no repair')
            survival = 1.
            for probability, hazard in zip(p, q):
                survival *= 1-hazard
                if not math.isclose(probability, 1-survival, abs_tol=1e-12):
                    raise ValueError('Hazard/cumulative probability mismatch')
            result.append(dict(row_id=request.row_id, probabilities_by_day=dict(zip(('30', '60', '90'), p)),
                               interval_hazards=q, status='EXPLORATORY'))
        return dict(base, status='AVAILABLE', predictions=result)
    except Exception as exc:
        return dict(base, status='UNAVAILABLE', reason='FITTED_MODEL_OUTPUT_OR_RUNTIME_INVALID:' + type(exc).__name__)


__all__ = ['TextRequest', 'predict_batch']
