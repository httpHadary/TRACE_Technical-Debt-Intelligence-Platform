"""Offline SATD entry points using the merged canonical CodeBERT interface."""
import json
from pathlib import Path

from .satd_inference import SATDPredictor, build_output_record


def load_predictor(model_path):
    """Only local assets are accepted here; never fall back to the Hub."""
    path = Path(model_path)
    if not path.is_dir():
        raise FileNotFoundError('Local SATD model directory is unavailable')
    return SATDPredictor(model_path=path)


def classify_comments(comments, *, repository_id, commit_sha, predictor=None,
                      model_path=None, detector='codebert'):
    """Return independent evidence, with no inferred remediation minutes.

    A loaded predictor is reused for the whole batch. Rules are an explicit
    candidate detector, not neural evidence or calibrated probabilities.
    """
    if detector not in ('rules', 'codebert'):
        raise ValueError('detector must be rules or codebert')
    if detector == 'codebert' and predictor is None and model_path is None:
        return dict(status='NOT_CONFIGURED', detector=detector, evidence=[], errors=[],
                    reason='LOCAL_MODEL_OR_INJECTED_PREDICTOR_REQUIRED')
    if detector == 'codebert' and predictor is None:
        try:
            predictor = load_predictor(model_path)
        except Exception as exc:
            return dict(status='UNAVAILABLE', detector=detector, evidence=[],
                        errors=[dict(code='MODEL_LOAD_FAILED', type=type(exc).__name__)])
    records, errors = [], []
    for index, comment in enumerate(comments):
        try:
            if not isinstance(comment, dict) or not isinstance(comment.get('text'), str) or not comment['text'].strip():
                raise ValueError('Nonempty comment text required')
            if detector == 'rules':
                from .satd_service import _classify_comment
                record = _classify_comment(repository_id, commit_sha, comment.get('file_path'),
                                           comment.get('module_id'), {
                                               'text': comment['text'],
                                               'start_line': comment.get('line_start'),
                                               'end_line': comment.get('line_end')})
            else:
                record = build_output_record(
                    predictor, comment['text'], repository_id=repository_id, commit_sha=commit_sha,
                    **{key: comment.get(key) for key in ('file_path', 'language', 'line_start', 'line_end')})
            json.dumps(record, allow_nan=False)
            records.append(record)
        except Exception as exc:
            errors.append(dict(code='COMMENT_INFERENCE_FAILED', index=index, type=type(exc).__name__))
    return dict(status='PARTIAL' if errors and records else 'UNAVAILABLE' if errors else 'AVAILABLE',
                detector=detector, evidence=records, errors=errors,
                model_source=getattr(predictor, 'model_source', 'INJECTED') if detector == 'codebert' else None)


def classify_repository_snapshot(repo_path, *, repository_id, commit_sha,
                                 snapshot_time_utc, model_path, model_version):
    """Extract comments from the exact selected Git revision and classify them."""
    from . import satd_service

    import modules
    from contracts import digest

    decision = modules.detect_strategy(repo_path, commit_sha)
    decision['repository_id'] = str(repository_id)
    decision['mapping_id'] = digest({key: value for key, value in decision.items()
                                     if key != 'mapping_id'})
    mapper = modules.mapper_for_commit(repo_path, commit_sha, decision)
    snapshot = satd_service.build_snapshot(
        repo_path, commit_sha, repository_id, mapper,
        snapshot_time_utc=snapshot_time_utc,
    )
    if snapshot['snapshot_status'] != 'OBSERVED':
        return dict(
            status='UNAVAILABLE', detector='codebert', evidence=[],
            errors=[dict(code='EXTRACTION_UNAVAILABLE',
                         failed_files=len(snapshot['extraction_failures']))],
            snapshot_id=snapshot['snapshot_id'],
            snapshot_sha256=snapshot['snapshot_sha256'],
            comments_analyzed=0,
            model_version=model_version,
        )

    comments = [
        dict(text=comment['comment_text'], file_path=comment['file_path'],
             language='Java', line_start=comment['start_line'],
             line_end=comment['end_line'])
        for comment in snapshot['comments']
    ]
    result = classify_comments(
        comments, repository_id=repository_id, commit_sha=commit_sha,
        model_path=model_path, detector='codebert',
    )
    result.update(
        snapshot_id=snapshot['snapshot_id'],
        snapshot_sha256=snapshot['snapshot_sha256'],
        comments_analyzed=len(comments),
        model_version=model_version,
    )
    return result


class CodeBERTAdapter:
    """Bridge #296's snapshot interface to canonical #300 neural evidence.

    The snapshot's rule counts remain independent; neural records are kept by
    this adapter for callers, never converted into effort or rule features.
    """
    def __init__(self, predictor, *, repository_id, commit_sha, version):
        if not isinstance(version, str) or not version.strip():
            raise ValueError('Explicit local predictor version required')
        self.predictor = predictor
        self.repository_id = repository_id
        self.commit_sha = commit_sha
        self.version = version
        self.evidence = []

    def annotate(self, comment):
        record = build_output_record(
            self.predictor, comment['text'], repository_id=self.repository_id,
            commit_sha=self.commit_sha, file_path=comment['file_path'], language='Java',
            line_start=comment['start_line'], line_end=comment['end_line'])
        self.evidence.append(record)
        return record['classification']['label'] == 'SATD'
