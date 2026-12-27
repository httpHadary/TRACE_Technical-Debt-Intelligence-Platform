"""Compare distinct source and classfile evidence for self-contained Java trees."""

import argparse
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from app.file_risk.java_migrations import scan

from ..harness import digest, read, write
from ..transfer.compiler import relationship
from .repairs import HERE, documents


def reach(edges):
    direct = defaultdict(set)
    for caller, dependency in edges:
        direct[dependency].add(caller)
    result = set()
    for seed in direct:
        waiting = list(direct[seed])
        reached = {seed}
        while waiting:
            source = waiting.pop()
            if source not in reached:
                reached.add(source)
                result.add((source, seed))
                waiting.extend(direct.get(source, ()))
    return result


def compare(left, right):
    return dict(
        source=len(left),
        classfile=len(right),
        intersection=len(left & right),
        only_source=sorted(left - right)[:8],
        only_classfile=sorted(right - left)[:8],
        source_hash=digest(sorted(left)),
        classfile_hash=digest(sorted(right)),
    )


def measure(case, cache):
    with TemporaryDirectory() as directory:
        work = Path(directory)
        root = work / "source"
        for filename, raw in documents(case, "before", cache).items():
            path = root / filename.removeprefix("src/main/java/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        evidence = relationship(root, work)
        coverage, _, calls = scan(root)
        source = set(evidence["source_edges"])
        compiled = set(evidence["bytecode"]["edges"])
        if coverage["errors"] or evidence["source"]["status"]["errors"]:
            raise ValueError("Incomplete attribution")
        return dict(
            project=case["project"],
            coverage=coverage,
            calls=len(calls),
            call_only=sorted(set(calls) - source),
            direct=compare(source, compiled),
            reverse_reachability=compare(reach(source), reach(compiled)),
            unmapped=evidence["bytecode"]["unmapped"],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    write(
        args.out,
        [
            measure(c, args.cache)
            for c in read(HERE / "repairs.json")
            if c["project"] in ("apache/commons-codec", "jhy/jsoup")
        ],
    )
