"""Post-hoc boundary diagnostics. Keep the original pair outcome unchanged."""

import argparse
from difflib import SequenceMatcher
from pathlib import Path

from ..harness import read, write
from .repairs import HERE, covers, documents, targets


def lines(raw):
    return raw.decode().splitlines()


def site_audit(target, before, after, candidates):
    path = target["path"]
    start, end = target["start"], target["end"]
    old = lines(before[path])
    new = lines(after[path]) if path in after else []
    unchanged = set()
    for i, _, n in SequenceMatcher(None, old, new, autojunk=False).get_matching_blocks():
        unchanged.update(range(i + 1, i + n + 1))
    changed = [line for line in range(start, end + 1) if line not in unchanged]
    direct = any(new[i : i + end - start + 1] == old[start - 1 : end] for i in range(len(new)))
    witnesses = [s for s in candidates if covers(s, target)]
    closest = min(witnesses, key=lambda s: s["end"] - s["start"], default=None)
    return dict(
        path=path,
        start=start,
        end=end,
        changed=changed,
        path_exists=path in after,
        same_lines_anywhere_in_path=direct,
        closest=closest,
        exact=bool(closest and closest["start"] == start and closest["end"] == end),
    )


def main(cache):
    rows = []
    for case in read(HERE / "repairs.json"):
        run = read(HERE / "evidence" / (case["partition"] + ".json"))
        r = next(item for item in run["results"] if item["project"] == case["project"])
        b, a = [documents(case, stage, cache) for stage in ("before", "after")]
        if targets(case, b) != r["expected"]:
            raise ValueError(case["project"])
        candidates = (r["arms"]["statements"]["match"] or {}).get("sites", [])
        details = [site_audit(t, b, a, candidates) for t in r["expected"]]
        rows.append(
            dict(
                project=case["project"],
                partition=case["partition"],
                sites=details,
                exact_pair=all(d["exact"] for d in details),
            )
        )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    write(args.out, main(args.cache))
