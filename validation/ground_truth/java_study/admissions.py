"""Cross-project MAT comments and independently mapped Java SATDBailiff intervals."""

import argparse
import re
import resource
import time
from collections import Counter
from pathlib import Path

from app.satd.context import review_comments
from app.satd.java_admissions import candidates, train
from app.satd.satd_service import RULES
from sklearn.metrics import average_precision_score

from ..harness import digest, file_digest, read, write
from ..predictive import classify_metrics
from ..source_level.public import acquire_comments, comment_identity, select_comments

HERE = Path(__file__).parent
TRAIN = "Ant ArgoUML Columba EMF Hibernate JEdit JFreeChart JMeter JRuby SQuirrel Tomcat".split()
VALIDATE = "Dubbo Maven SpringFramework".split()
TEST = "Hive Poi Storm Zookeeper".split()


def load(directory, projects):
    seen = set()
    data, stats = {}, {}
    for project in projects:
        source, target = [directory / (prefix + "--" + project + ".txt") for prefix in ("data", "label")]
        texts, labels = [], []
        excluded = Counter()
        keys = set()
        for text, label in zip(source.read_text().split("\n"), target.read_text().split("\n"), strict=True):
            if not text and not label:
                continue
            if label not in {"positive", "negative"}:
                raise ValueError(project)
            key = re.sub(r"\d+", "0", " ".join(re.findall(r"\w+", text.casefold())))
            if not key or key in seen:
                excluded["empty_or_prior_project"] += 1
                continue
            if key in keys:
                excluded["within_project"] += 1
                continue
            keys.add(key)
            texts.append(text)
            labels.append(label == "positive")
        seen.update(keys)
        data[project] = texts, labels
        stats[project] = dict(
            n=len(labels),
            positive=sum(labels),
            excluded=excluded,
            source=file_digest(source),
            labels=file_digest(target),
        )
    return data, stats


def combined(data, names):
    return tuple([v for name in names for v in data[name][k]] for k in (0, 1))


def evaluate(texts, labels, models):
    rules = [any(rx.search(text) for _, rx in RULES) for text in texts]
    context = [
        review_comments(text, [dict(start_line=1, end_line=1, text=text)])[0]["review_status"] == "CANDIDATE"
        for text in texts
    ]
    answers = {"rules": rules, "context": context}
    strong = [
        any(rx.search(text) for key, rx in RULES if key in {"TODO", "FIXME", "XXX", "HACK"}) for text in texts
    ]
    answers["four_markers"] = strong
    result = {}
    for name, model in models.items():
        scores = model.decision_function(texts)
        answers[name] = (scores >= 0).tolist()
        answers[name + "_or_rule"] = [a or b for a, b in zip(answers[name], rules)]
        if name == "phrases":
            for cutoff in (0.25, 0.5, 0.75, 1.0):
                answers[f"phrases_{cutoff}"] = (scores >= cutoff).tolist()
                answers[f"four_plus_{cutoff}"] = [m or bool(v >= cutoff) for m, v in zip(strong, scores)]
        result[name] = dict(ap=float(average_precision_score(labels, scores)))
    for name, pred in answers.items():
        result.setdefault(name, {}).update(
            classify_metrics(labels, pred),
            predictions=digest(pred),
            marker_free_recovered=sum(1 for p, y, m in zip(pred, labels, rules) if p and y and not m),
        )
    result["marker_free_positive"] = sum(y and not m for y, m in zip(labels, rules))
    return result


def locations(workbook, cache, model):
    rows, _ = select_comments(workbook, per_project=1000)
    ids = read(HERE.parent / "transfer/satd_population.json")["java_ids"]
    evidence = []
    for row, sources in acquire_comments([r for r in rows if r["id"] in ids], cache):
        entry = dict(id=row["id"], status=row["status"])
        if sources:
            for stage, source in zip(("before", "after"), sources):
                found = list(candidates(source, model))
                matches = [
                    c
                    for c in found
                    if comment_identity(c["text"]) == comment_identity(row["text"])
                    and (stage == "after" or (c["start_line"], c["end_line"]) == (row["start"], row["end"]))
                ]
                entry[stage] = dict(
                    total=len(found),
                    exact=[
                        dict(
                            start=c["start_line"],
                            end=c["end_line"],
                            rules=c["rule_ids"],
                            evidence=c["evidence"],
                            margin=c["margin"],
                        )
                        for c in matches
                    ],
                )
            entry["provenance"] = row["provenance"]
        evidence.append(entry)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mat", type=Path)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    started = time.perf_counter()
    panel = TEST if args.final else VALIDATE
    data, stats = load(args.mat, TRAIN + VALIDATE + (TEST if args.final else []))
    models = {
        name: train(*combined(data, TRAIN), bigrams=flag)
        for name, flag in [("words", False), ("phrases", True)]
    }
    fitted = time.perf_counter()
    metrics = {p: evaluate(*data[p], models) for p in panel}
    metrics["pooled"] = evaluate(*combined(data, panel), models)
    anchors = locations(args.workbook, args.cache, models["phrases"])
    write(
        args.out,
        dict(
            population=stats,
            metrics=metrics,
            anchors=anchors,
            preparation_seconds=fitted - started,
            wall_seconds=time.perf_counter() - started,
            rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        ),
    )
    for project, rows in metrics.items():
        print(project, {name: round(row["f1"], 3) for name, row in rows.items() if isinstance(row, dict)})
    print("Exact", sum(bool(r.get("before", {}).get("exact")) for r in anchors))


if __name__ == "__main__":
    main()
