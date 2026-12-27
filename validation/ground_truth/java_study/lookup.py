"""Post-study engineering check. Compare exact ordered results for deterministic line queries."""

import argparse
import resource
from pathlib import Path
from time import perf_counter

from app.file_risk.java_inspect import ReviewSession
from app.file_risk.java_review import peers, review

from ..harness import digest, read, write
from .repairs import HERE, documents


def measure(case, cache):
    docs = documents(case, "before", cache)
    baseline, _ = review(docs)
    positions = sorted(
        {(s["path"], s["start"]) for r in baseline for s in r["sites"]}, key=lambda pos: digest(pos)
    )[:200]
    start = perf_counter()
    direct = [[r["id"] for r in peers(baseline, p, l)] for p, l in positions]
    direct_time = perf_counter() - start
    del baseline
    start = perf_counter()
    session = ReviewSession(docs)
    indexed = perf_counter()
    result = [[r["id"] for r in session.related(p, l)] for p, l in positions]
    end = perf_counter()
    if direct != result:
        raise ValueError(case["project"])
    return dict(
        project=case["project"],
        queries=len(positions),
        evidence=digest([positions, result]),
        direct_seconds=direct_time,
        build_seconds=indexed - start,
        indexed_seconds=end - indexed,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    results = [measure(c, args.cache) for c in read(HERE / "repairs.json")]
    write(args.out, dict(results=results, max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
