"""Run the frozen lexical and Java statement indexes on pinned repository snapshots."""

import argparse
import math
import resource
import tarfile
import time
from hashlib import sha256
from pathlib import Path

from app.file_risk.java_review import peers, rank, review

from ..harness import digest, read, write
from ..specialization import clones
from .acquire import fetch

HERE = Path(__file__).parent


def documents(case, stage, cache):
    revision = case[stage]
    path = cache / (revision + ".tgz")
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        url = f"https://codeload.github.com/{case['project']}/tar.gz/{revision}"
        fetch((path, url))
    files = {}
    with tarfile.open(path) as archive:
        for item in archive:
            root, _, name = item.name.partition("/")
            if not item.isfile() or not name.endswith(".java"):
                continue
            if not root.endswith(revision) or ".." in name.split("/") or name in files:
                raise ValueError(item.name)
            scope = case["scope"]
            included = scope in "/" + name if scope.startswith("/") else name.startswith(scope)
            if included:
                files[name] = archive.extractfile(item).read()
    if not files:
        raise ValueError(case)
    return files


def targets(case, docs):
    expected = []
    for stem, start, end in case["sites"]:
        (path,) = [p for p in docs if p.endswith("/" + stem + ".java")]
        lines = docs[path].decode().splitlines()
        if not 1 <= start <= end <= len(lines):
            raise ValueError(path)
        expected.append(
            dict(
                path=path,
                start=start,
                end=end,
                sha256=sha256("\n".join(lines[start - 1 : end]).encode()).hexdigest(),
            )
        )
    return expected


def covers(span, target):
    return (
        span["path"] == target["path"] and span["start"] <= target["start"] and span["end"] >= target["end"]
    )


def matched(row, expected):
    if "sites" in row:
        return any(
            covers(a, expected[0]) and covers(b, expected[1])
            for a in row["sites"]
            for b in row["sites"]
            if a["path"] != b["path"] or a["start"] > b["end"] or b["start"] > a["end"]
        )
    spans = {
        s["occurrence"]: dict(path=s["path"], start=s["span_start"], end=s["span_end"])
        for s in row["locations"]
    }
    return any(
        covers(spans[a], expected[i]) and covers(spans[b], expected[1 - i])
        for a, b in row["verified_pairs"]
        for i in (0, 1)
    )


def score(rows, expected):
    winner = next(((rank, row) for rank, row in enumerate(rows, 1) if matched(row, expected)), None)
    return dict(
        count=len(rows),
        order=digest([r["id"] for r in rows]),
        rank=winner[0] if winner else None,
        match=winner[1] if winner else None,
    )


def summary(ranks):
    n = len(ranks)
    return dict(
        n=n,
        hits=sum(bool(r) for r in ranks),
        mrr=sum(1 / r for r in ranks if r) / n,
        ndcg10=sum(1 / math.log2(r + 1) for r in ranks if r and r <= 10) / n,
        recall={str(k): sum(bool(r and r <= k) for r in ranks) / n for k in (1, 5, 10, 25)},
    )


def run(case, cache):
    docs = documents(case, "before", cache)
    expected = targets(case, docs)
    timing, arms, snapshots = {}, {}, {}
    start = time.perf_counter()
    units, coverage = clones.inventory(docs)
    groups, _ = clones.indexed_spans(units)
    timing["lexical"] = time.perf_counter() - start
    for order in ("coverage", "length"):
        arms[order] = score(clones.queue(groups, order), expected)
    cursor = expected[0]
    arms["lexical_cursor"] = score(
        [
            row
            for row in clones.queue(groups, "length")
            if any(
                s["path"] == cursor["path"] and s["span_start"] <= cursor["start"] <= s["span_end"]
                for s in row["locations"]
            )
        ],
        expected,
    )
    del groups, units
    for stage in ("before", "after"):
        if stage == "after":
            docs = documents(case, stage, cache)
        start = time.perf_counter()
        rows, stats = review(docs)
        timing[stage] = time.perf_counter() - start
        snapshots[stage] = dict(
            stats,
            candidates=len(rows),
            source_manifest=digest({path: sha256(raw).hexdigest() for path, raw in docs.items()}),
        )
        if stage == "before":
            arms["statements"] = score(rows, expected)
            arms["cursor"] = score(peers(rows, cursor["path"], cursor["start"]), expected)
            for order in ("savings", "markers", "within", "information"):
                arms[order] = score(rank(rows, order), expected)
            top = rows[:3]
        else:
            marker = case["after_evidence"]
            if marker and not any(marker.encode() in raw for raw in docs.values()):
                raise ValueError(marker)
            remaining = {row["id"] for row in rows}
            for arm in arms.values():
                if arm["match"] and "sites" in arm["match"]:
                    arm["same_group_after"] = arm["match"]["id"] in remaining
    return dict(
        project=case["project"],
        partition=case["partition"],
        arms=arms,
        expected=expected,
        snapshots=snapshots,
        lexical_coverage=coverage,
        top=top,
        seconds=timing,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("split", choices=["development", "validation", "evaluation"])
    args = parser.parse_args()
    results = []
    for case in read(HERE / "repairs.json"):
        if case["partition"] != args.split:
            continue
        result = run(case, args.cache)
        results.append(result)
        print(case["project"], {k: v["rank"] for k, v in result["arms"].items()}, flush=True)
    scores = {k: summary([r["arms"][k]["rank"] for r in results]) for k in results[0]["arms"]}
    write(
        args.out,
        dict(results=results, scores=scores, max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
    )


if __name__ == "__main__":
    main()
