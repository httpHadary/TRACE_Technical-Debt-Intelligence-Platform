"""Chronological Java co-edit calibration against upstream dev. No database writes."""

import argparse
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import pandas as pd
from app.file_risk.java_migrations import scan

from ..harness import digest, file_digest, write
from .history import events
from .repairs import documents

HEADS = {
    "pool": "c326e5e98362a633b6da3d5d388731f8cb1160c3",
    "collections": "634fbbb798ca6937f6288ada71428ede5b1a11dc",
    "dbutils": "82cf435ce225096c10ce0e00ba83f6b82e9ffd35",
    "configuration": "0698bb2d7ccfa4114712bfd2d55348b9c2be2335",
}
UPSTREAM = "53eb0b0c451d1b77878e28aa0af624af82874af52cd8202bf99924b4808514f3"


def counts(edge, history):
    # Stop at the first path turnover in either direction from the graph snapshot.
    src, tgt = edge
    n = joint = 0
    for _, delta in history:
        if (delta["A"] | delta["D"]) & {src, tgt}:
            break
        if src in delta["M"]:
            n += 1
            joint += int(tgt in delta["M"])
    return n, joint


def estimate(sample, k):
    n, y = sample.T
    if (y > n).any() or (y < 0).any() or n.sum() <= 0 or k <= 0:
        raise ValueError("Invalid exposures or shrinkage")
    return (y + k * y.sum() / n.sum()) / (n + k)


def score(future, p):
    n, y = future.T
    if not n.sum():
        raise ValueError("No later observations")
    return dict(
        brier=float(np.sum(y * (1 - p) ** 2 + (n - y) * p**2) / n.sum()),
        mean_prediction=float(n @ p / n.sum()),
    )


def temporal_k(sample, validation):
    return float(min(np.logspace(-4, 5, 361), key=lambda k: score(validation, estimate(sample, k))["brier"]))


def run(api, cache, name, end):
    start = perf_counter()
    slug = "commons-" + name
    spec = dict(project="apache/" + slug, before=end, scope="src/main/java/")
    _, _, history = events(cache / "repos" / slug, spec)
    if len(history) < 141:
        raise ValueError(slug)
    revision = history[-121][0]
    docs = documents(dict(spec, before=revision), "before", cache / "archives")
    with TemporaryDirectory() as tmp:
        for path, raw in docs.items():
            dest = Path(tmp) / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        coverage, _, graph = scan(tmp)
    edges = sorted(graph)
    incoming = Counter()
    for (_, t), weight in graph.items():
        incoming[t] += weight
    train = np.array([counts(edge, reversed(history[:-120])) for edge in edges])
    validation = np.array([counts(edge, history[-120:-80]) for edge in edges])
    k = temporal_k(train, validation)
    kept = [
        i for i, e in enumerate(edges) if not any(set(e) & (d["A"] | d["D"]) for _, d in history[-120:-80])
    ]
    sample = (train + validation)[kept]
    if not kept:
        return dict(
            project=spec["project"],
            graph_at=revision,
            end=end,
            coverage=coverage,
            edges=len(edges),
            kept=0,
            status="ALL_PATHS_TURNED_OVER",
            validation_start=history[-120][0],
            test_start=history[-80][0],
        )
    rows = []
    for i, (n, y) in zip(kept, sample, strict=True):
        s, t = edges[i]
        rows.append(
            dict(
                from_file_id=s,
                to_file_id=t,
                n_i=n,
                n_ij=y,
                reference_count=graph[s, t],
                total_refs_into_target=incoming[t],
                dependency_types="usage",
            )
        )
    frame = api.prepare_edges(pd.DataFrame(rows), set(docs))
    legacy, _, rates, _ = api.choose_kappa(frame)
    previous = api.calculate_weights(frame, legacy, rates).edge_strength.to_numpy()
    if not np.allclose(previous, estimate(sample, legacy)):
        raise ValueError("Formula mismatch")
    n, y = sample.T
    predictions = dict(
        pooled=np.full(len(n), y.sum() / n.sum()),
        upstream=previous,
        unit=estimate(sample, 1),
        temporal=estimate(sample, k),
    )
    prediction_digest = digest({a: p.tolist() for a, p in predictions.items()})
    test = np.array([counts(edges[i], history[-80:]) for i in kept])
    return dict(
        project=spec["project"],
        graph_at=revision,
        end=end,
        coverage=coverage,
        edges=len(edges),
        kept=len(kept),
        history=len(history),
        validation_start=history[-120][0],
        test_start=history[-80][0],
        upstream_k=legacy,
        temporal_k=k,
        validation=validation.sum(axis=0).tolist(),
        fit=sample.sum(axis=0).tolist(),
        test=test.sum(axis=0).tolist(),
        prediction_digest=prediction_digest,
        evidence=digest(
            [[edges[i], x.tolist(), z.tolist()] for i, x, z in zip(kept, sample, test, strict=True)]
        ),
        scores={a: score(test, p) for a, p in predictions.items()},
        wall_seconds=perf_counter() - start,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    if file_digest(args.upstream) != UPSTREAM:
        raise ValueError("Check the upstream version")
    spec = spec_from_file_location("upstream", args.upstream)
    api = module_from_spec(spec)
    spec.loader.exec_module(api)
    results = []
    for name, end in HEADS.items():
        result = run(api, args.cache, name, end)
        results.append(result)
        print(name, result.get("test"), result.get("scores", result.get("status")), flush=True)
    write(args.out, results)
