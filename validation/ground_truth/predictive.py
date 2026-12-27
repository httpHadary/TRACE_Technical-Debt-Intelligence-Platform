"""Prediction metrics and pinned checkpoint validation for the Java study."""
from collections import Counter
from pathlib import Path
from .harness import Blocked, file_digest, read

PUBLIC = read(Path(__file__).with_name("java_study") / "checkpoints.json")

def verify_assets(root, key):
    model = PUBLIC[key]
    for name, expected in model["artifacts"].items():
        path = root / name
        if not path.is_file() or path.is_symlink():
            raise Blocked(f"Missing regular pinned {key} artifact {name}")
        if file_digest(path) != expected:
            raise ValueError(f"Wrong {key} fingerprint for {name}")
    return model


def classify_metrics(labels, predictions):
    labels, predictions = list(labels), list(predictions)
    if len(labels) != len(predictions) or not labels:
        raise ValueError("Nonempty aligned label and prediction rows required")
    if any(type(label) is not bool for label in labels) or any(
        type(label) is not bool and label is not None for label in predictions
    ):
        raise ValueError("Expected binary reference labels and binary predictions or abstentions")
    counts = Counter(zip(labels, predictions))
    tp, fp, tn, fn = (counts[p] for p in ((True, True), (False, True), (False, False), (True, False)))
    positive_abstentions = counts[(True, None)]
    covered = tp + fp + tn + fn
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn + positive_abstentions) if tp + fn + positive_abstentions else None
    denominator = 2 * tp + fp + fn + positive_abstentions
    return dict(n=len(labels), covered=covered, coverage=covered / len(labels), tp=tp, fp=fp, tn=tn, fn=fn,
                positive_abstentions=positive_abstentions, negative_abstentions=counts[(False, None)],
                precision=precision, recall=recall, f1=2 * tp / denominator if denominator else None,
                accuracy_if_covered=(tp + tn) / covered if covered else None,
                correct_over_all=(tp + tn) / len(labels))
