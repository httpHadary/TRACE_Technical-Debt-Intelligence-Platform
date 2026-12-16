"""Exploratory reuse of professionally rated Java methods. Project-wise cross-fitting."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..harness import digest, file_digest, read, write
from ..predictive import classify_metrics
from ..transfer.retrieve import descendants, parser_for
from ..transfer.smells import feature

HERE = Path(__file__).parent


def ownership(source, parser):
    root = parser.parse(("class Scope {\n" + source + "\n}").encode()).root_node
    method = next(n for n in descendants(root) if n.type in {"method_declaration", "constructor_declaration"})
    params = {
        n.child_by_field_name("name").text
        for n in method.child_by_field_name("parameters").named_children
        if n.child_by_field_name("name")
    }
    receivers = defaultdict(set)
    internal = 0
    reads = Counter()
    for node in descendants(method.child_by_field_name("body")):
        if node.type not in {"method_invocation", "field_access"}:
            continue
        receiver = node.child_by_field_name("object")
        if receiver is None or receiver.type in {"this", "super"}:
            internal += 1
            continue
        if receiver.type != "identifier" or receiver.text[:1].isupper():
            continue
        member = node.child_by_field_name("name") or node.child_by_field_name("field")
        if not member:
            continue
        receivers[receiver.text].add(member.text)
        if node.type == "field_access" or member.text.startswith((b"get", b"is")):
            reads[receiver.text] += 1
    sizes = {name: len(fields) for name, fields in receivers.items()}
    dominant = max(sizes.values(), default=0)
    return [
        dominant,
        max((sizes.get(p, 0) for p in params), default=0),
        dominant / max(1, sum(sizes.values()) + internal),
        max(reads.values(), default=0),
        internal,
    ]


def study(cache):
    receipt = read(HERE.parent / "transfer/evidence/smells.json")
    parser = parser_for(".java")
    rows = []
    for item in receipt["selection"]:
        if item["status"] != "OBSERVED":
            continue
        url = f"https://raw.githubusercontent.com/{item['project']}/{item['revision']}/{quote(item['path'], safe='/')}"
        file = cache / digest(url)
        if file_digest(file) != item["blob_sha256"]:
            raise ValueError(item["id"])
        source = "\n".join(file.read_bytes().decode().split("\n")[item["start"] - 1 : item["end"]])
        _, shape, features = feature(source, parser)
        rows.append(
            dict(
                id=item["id"],
                project=item["project"],
                task=item["smell"],
                label=item["label"],
                shape=digest(shape),
                baseline=features,
                relative=ownership(source, parser),
            )
        )
    results = {}
    for task in sorted({r["task"] for r in rows}):
        subset = [r for r in rows if r["task"] == task]
        for project in sorted({r["project"] for r in subset}):
            test = [r for r in subset if r["project"] == project]
            omit = {r["shape"] for r in test}
            train = [r for r in subset if r["project"] != project and r["shape"] not in omit]
            for arm in ["baseline", "relative"]:
                model = make_pipeline(
                    StandardScaler(), LogisticRegression(C=0.1, class_weight="balanced", max_iter=500)
                )
                model.fit([r[arm] for r in train], [r["label"] for r in train])
                for r, score in zip(test, model.predict_proba([r[arm] for r in test])[:, 1], strict=True):
                    r.setdefault("scores", {})[arm] = float(score)
        labels = [r["label"] for r in subset]
        results[task] = {}
        for arm in ["baseline", "relative"]:
            predictions = [r["scores"][arm] for r in subset]
            results[task][arm] = dict(
                classify_metrics(labels, [v >= 0.5 for v in predictions]),
                ap=float(average_precision_score(labels, predictions)),
            )
    return dict(metrics=results, examples=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    write(args.out, study(args.cache))
