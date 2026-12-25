"""Replay observed Java changes. Predictions use only earlier first-parent events."""

import argparse
import resource
import statistics
import subprocess
import time
from collections import defaultdict
from math import log2
from pathlib import Path

from app.file_risk.java_history import ChangeIndex

from ..harness import digest, read, write

HERE = Path(__file__).parent


def measure(order, relevant):
    ranks = [i for i, path in enumerate(order, 1) if path in relevant]
    if len(ranks) != len(relevant) or not ranks:
        raise ValueError("Incomplete review universe")
    ideal = sum(1 / log2(i + 1) for i in range(1, min(len(ranks), 10) + 1))
    scores = dict(mrr=1 / ranks[0], ndcg10=sum(1 / log2(i + 1) for i in ranks if i <= 10) / ideal)
    for k in (1, 5, 10):
        hits = sum(i <= k for i in ranks)
        scores[f"r{k}"] = hits / len(ranks)
        scores[f"p{k}"] = hits / min(k, len(order))
    return scores


def events(repo, case):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, "-c", "core.quotePath=false", *args], text=True)

    def eligible(path):
        return path.endswith(".java") and (
            case["scope"] in "/" + path if case["scope"].startswith("/") else path.startswith(case["scope"])
        )

    if git("rev-parse", "--is-shallow-repository").strip() != "false":
        raise ValueError("Need history")
    log = git(
        "log",
        "--first-parent",
        "--diff-merges=first-parent",
        "--no-renames",
        "--name-status",
        "--format=%x1e%H",
        "-1500",
        case["before"],
    )
    commits = []
    for chunk in log.split("\x1e")[1:]:
        revision, *entries = chunk.strip().splitlines()
        changes = defaultdict(set)
        for line in filter(None, entries):
            status, path = line.split("\t", 1)
            if eligible(path):
                changes[status].add(path)
        if changes:
            commits.append((revision, changes))
    files = set(filter(eligible, git("ls-tree", "-r", "--name-only", case["before"]).splitlines()))
    final = files.copy()
    for _, change in commits:
        files.difference_update(change["A"])
        files.update(change["D"])
    return files, final, commits[::-1]


def replay(repo, case):
    files, final, commits = events(repo, case)
    index = ChangeIndex()
    ledger, history = [], []
    scores = defaultdict(lambda: defaultdict(list))
    for i, (sha, change) in enumerate(commits):
        relevant = change["M"] & files
        if i >= max(20, len(commits) - 80) and relevant:
            trial = dict(revision=sha, files=len(files), observed=sorted(relevant), top={})
            for mode in ("activity", "conditional"):
                seed = None
                arms = ["frequency", "recent"]
                if mode == "conditional":
                    if len(relevant) < 2:
                        continue
                    seed = min(relevant, key=lambda p: digest(["seed-v1", p]))
                    trial["seed"] = seed
                    arms += ["directory", "joint", "joint_recent", "joint_directory"]
                for arm in arms:
                    order = index.rank(files, arm, seed)
                    trial["top"][mode + "_" + arm] = digest(order[:10])
                    scores[mode][arm].append(measure(order, relevant - {seed}))
            ledger.append(trial)
        active = change["A"] | change["M"]
        index.observe(active, change["D"])
        files.update(active)
        files.difference_update(change["D"])
        history.append([sha, sorted(active), sorted(change["D"])])
    if files != final:
        raise ValueError("Inventory drift")
    metrics = {
        mode: {
            arm: dict(n=len(rows), **{key: statistics.mean(row[key] for row in rows) for key in rows[0]})
            for arm, rows in values.items()
        }
        for mode, values in scores.items()
    }
    return dict(
        project=case["project"],
        partition=case["partition"],
        events=len(commits),
        files=len(files),
        history=digest(history),
        trials=digest(ledger),
        metrics=metrics,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repos", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--final", action="store_true")
    args = parser.parse_args()
    start = time.perf_counter()
    rows = []
    for case in read(HERE / "repairs.json"):
        if (case["partition"] == "evaluation") != args.final:
            continue
        row = replay(args.repos / case["project"].split("/")[-1], case)
        rows.append(row)
        print(
            row["project"],
            {
                mode: [(arm, round(m["r5"], 3)) for arm, m in values.items()]
                for mode, values in row["metrics"].items()
            },
            flush=True,
        )
    write(
        args.out,
        dict(
            results=rows,
            wall_seconds=time.perf_counter() - start,
            rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        ),
    )


if __name__ == "__main__":
    main()
