"""Read-only Java review at one or more locations of a fixed source snapshot."""

import argparse
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from app.satd.java_admissions import candidates

from .java_migrations import findings, scan
from .java_review import peers, review

MARKERS = {"TODO", "FIXME", "XXX", "HACK"}


def marked(source):
    """Preserve overlapping source hypotheses. No count of distinct debts is implied."""
    return [entry for entry in candidates(source) if MARKERS.intersection(entry["rule_ids"])]


def inventory(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in root.rglob("*.java")
        if p.is_file() and not p.is_symlink()
    }


class ReviewSession:
    """Build once per immutable revision. Queries never read from a different checkout."""

    def __init__(self, documents):
        self._docs = {p: raw for p, raw in documents.items() if p.endswith(".java")}
        if not self._docs:
            raise ValueError("No Java sources")
        hashes = sorted((p, sha256(raw).hexdigest()) for p, raw in self._docs.items())
        self.snapshot = sha256(json.dumps(hashes, separators=(",", ":")).encode()).hexdigest()
        self._hashes = dict(hashes)
        groups, self.coverage = review(self._docs)
        self._groups = defaultdict(list)
        for row in groups:
            for path in {s["path"] for s in row["sites"]}:
                self._groups[path].append(row)
        self._markers = {}
        self._stats = None
        self._apis = defaultdict(list)
        self._incoming = defaultdict(dict)
        self._outgoing = defaultdict(dict)

    @classmethod
    def open(cls, root, *, compiler=False):
        session = cls(inventory(root))
        if compiler:
            stats, calls, edges = scan(root)
            if inventory(root) != session._docs:
                raise RuntimeError("Source changed during attribution")
            session._stats = stats
            for finding in findings(calls):
                session._apis[finding["path"]].append(finding)
            for (source, target), count in edges.items():
                session._incoming[target][source] = count
                session._outgoing[source][target] = count
        return session

    def related(self, path, line):
        return peers(self._groups.get(path, ()), path, line)

    def query(self, path, line, limit=10):
        if path not in self._docs or limit <= 0:
            raise ValueError("Supply a regular relative .java path and positive limit")
        raw = self._docs[path]
        if not 1 <= line <= raw.count(b"\n") + 1:
            raise ValueError("Line outside Java file")
        if path not in self._markers:
            self._markers[path] = marked(raw.decode("utf-8"))
        related = self.related(path, line)
        result = dict(
            snapshot_sha256=self.snapshot,
            file=path,
            line=line,
            source_sha256=self._hashes[path],
            coverage=self.coverage,
            peer_groups=len(related),
            peers=related[:limit],
            file_markers=self._markers[path],
        )
        if self._stats is not None:
            result["compiler"] = dict(
                coverage=self._stats,
                file_api_reviews=self._apis.get(path, []),
                direct_callers=self._incoming.get(path, {}),
                direct_dependencies=self._outgoing.get(path, {}),
                note="Static call sites only. Attribution errors or skipped files can hide references.",
            )
        return result


def inspect(root, path, line, *, compiler=False, limit=10):
    return ReviewSession.open(root, compiler=compiler).query(path, line, limit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("locations", nargs="+", metavar="PATH:LINE")
    parser.add_argument("--compiler", action="store_true")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    session = ReviewSession.open(args.root, compiler=args.compiler)
    for location in args.locations:
        path, _, line = location.rpartition(":")
        print(json.dumps(session.query(path, int(line), args.limit)))
