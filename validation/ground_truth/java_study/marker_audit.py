"""Describe marker errors on the already exposed MAT panel without fitting another detector."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from app.file_risk.java_inspect import MARKERS
from app.satd.context import review_comments
from app.satd.satd_service import RULES

from ..harness import digest, read, write
from .admissions import HERE, TEST, TRAIN, VALIDATE, load


def breakdown(texts, labels):
    status = defaultdict(Counter)
    misses = defaultdict(Counter)
    predictions = []
    for text, label in zip(texts, labels, strict=True):
        tags = [n for n, pattern in RULES if pattern.search(text)]
        marked = bool(MARKERS.intersection(tags))
        predictions.append(marked)
        context = review_comments(text, [dict(start_line=1, end_line=1, text=text)])[0]["review_status"]
        outcome = "positive" if label else "negative"
        status[context][outcome] += 1
        if not marked and tags:
            misses["+".join(tags)][outcome] += 1
    return dict(context=status, only_broader_rules=misses, marker_predictions=digest(predictions))


def run(mat):
    data, stats = load(mat, TRAIN + VALIDATE + TEST)
    archived = read(HERE / "evidence/satd-evaluation.json")
    if stats != archived["population"]:
        raise ValueError("MAT population mismatch")
    result = {}
    for name in TEST:
        row = breakdown(*data[name])
        if row["marker_predictions"] != archived["metrics"][name]["four_markers"]["predictions"]:
            raise ValueError("Primary arm changed")
        result[name] = row
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mat", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    write(args.out, run(args.mat))
