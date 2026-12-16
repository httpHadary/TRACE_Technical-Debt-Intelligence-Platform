"""Generate the project ledger from immutable receipts. No refitting."""

import gzip
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from ..harness import read

HERE = Path(__file__).parent
SPLITS = ("development", "validation", "evaluation")


def receipt(name):
    return read(HERE / "evidence" / (name + ".json"))


def table(title, headers, rows):
    print("\n##", title + "\n")
    print("| " + " | ".join(headers.split()) + " |")
    print("|" + "---|" * len(headers.split()))
    for row in rows:
        if len(row) != len(headers.split()):
            raise ValueError(row)
        print(
            "| "
            + " | ".join(f"{v:.3f}" if type(v) == float else "–" if v is None else str(v) for v in row)
            + " |"
        )


def main():
    print(
        "# Java project ledger\n\nD, V and E denote development, validation and evaluation. A dash means unavailable. Links go to maintainer diffs. Times are seconds from the initial runs. See [interpretation and limitations](REPORT.md)."
    )
    cases = {r["project"]: r for r in read(HERE / "repairs.json")}
    rows = []
    for split in SPLITS:
        for r in receipt(split)["results"]:
            p = r["project"]
            a = r["arms"]
            b = r["snapshots"]["before"]
            link = f"[{p}](https://github.com/{p}/commit/{cases[p]['after']})"
            rows.append(
                [
                    split[0].upper(),
                    link,
                    b["files"],
                    b["candidates"],
                    *[
                        a[k]["rank"]
                        for k in (
                            "length",
                            "coverage",
                            "statements",
                            "information",
                            "savings",
                            "within",
                            "markers",
                            "lexical_cursor",
                            "cursor",
                        )
                    ],
                    a["statements"].get("same_group_after"),
                    r["seconds"]["lexical"],
                    r["seconds"]["before"],
                ]
            )
    table(
        "Registered pair ranks and hash persistence after consolidation",
        "Set Commit Files Groups Lexical Coverage AST Info Volume Local Marker Lex@line AST@line Persists Lex-sec AST-sec",
        rows,
    )
    for task in ("migration", "wrapper"):
        rows = []
        for split in SPLITS[1:]:
            for r in receipt(task + "-" + split)["results"]:
                b = r["before"]
                c = b["coverage"]
                link = f"[{r['project']}](https://github.com/{r['project']}/commit/{r['after_id']})"
                pairs = list(zip(b["sites"], r["after"]["sites"], strict=True))
                rows.append(
                    [
                        r["partition"][0].upper(),
                        link,
                        len(pairs),
                        sum(x["compiler"] for x, y in pairs),
                        sum(x["compiler"] and y["replacement"] and not y["compiler"] for x, y in pairs),
                        sum(y["compiler"] for x, y in pairs),
                        len(b["traps"]),
                        c["files"],
                        len(c.get("skipped", [])),
                        c["calls"],
                        c["unresolved"],
                        c["errors"],
                        b["seconds"],
                    ]
                )
        table(
            "Raw " + task + " pairs and pre-change compiler coverage",
            "Set Commit Pairs Hits Rebound Stale Controls Files Skipped Calls Unbound Errors Seconds",
            rows,
        )
    rows = []
    for split in SPLITS[1:]:
        for r in receipt("history-" + split)["results"]:
            a, c = (r["metrics"][k] for k in ("activity", "conditional"))
            rows.append(
                [
                    r["partition"][0].upper(),
                    r["project"],
                    a["recent"]["n"],
                    a["frequency"]["r5"],
                    a["recent"]["r5"],
                    c["recent"]["n"],
                    *[
                        c[k]["r5"]
                        for k in ("recent", "directory", "joint", "joint_recent", "joint_directory")
                    ],
                    *[c["joint_directory"][k] for k in ("p5", "mrr", "ndcg10")],
                ]
            )
    table(
        "Activity and conditional co-edit retrieval at five. Last three columns describe joint count with directory tie-break",
        "Set Project Events Freq Recent Multi Recent Directory Joint Joint-last Joint-dir P@5 MRR nDCG10",
        rows,
    )
    rows = []
    for split in SPLITS[1:]:
        for p, m in receipt("satd-" + split)["metrics"].items():
            f = m["four_markers"]
            rows.append(
                [
                    split[0].upper(),
                    p,
                    f["n"],
                    f["tp"] + f["fn"],
                    m["marker_free_positive"],
                    *[m[k]["f1"] for k in ("context", "rules", "words", "phrases")],
                    f["precision"],
                    f["recall"],
                    f["f1"],
                ]
            )
    table(
        "Admissions F1 and primary four-marker performance",
        "Set Project N Positive Unmarked Context Rules Words Phrases P R F1",
        rows,
    )
    rows = []
    for d in receipt("calibration"):
        rows.append(
            [
                d["project"],
                d["edges"],
                d["kept"],
                d["coverage"]["errors"],
                *d.get("test", [None, None]),
                str(d.get("upstream_k", "–")),
                d.get("temporal_k"),
                *[
                    d.get("scores", {}).get(k, {}).get("brier")
                    for k in ("pooled", "upstream", "unit", "temporal")
                ],
            ]
        )
    table(
        "Temporal edge calibration. Lower Brier is better",
        "Project Edges Kept Errors Trials Joint K-old K-time Pooled Upstream Unit Temporal",
        rows,
    )
    data = json.loads(gzip.decompress((HERE / "evidence/forecast.json.gz").read_bytes()))
    rows = []
    for p, m in data["metrics"].items():
        rows.append(
            [
                p,
                m["1"]["n"],
                *[
                    round(m[h][a]["mae"], 1)
                    for h in ("1", "10", "30")
                    for a in ("persistence", "recent_mean", "drift", "chronos")
                ],
            ]
        )
    table(
        "Future principal MAE in minutes by analysis step. Persistence, recent mean, drift and Chronos-2 small",
        "Project Origins P1 M1 D1 C1 P10 M10 D10 C10 P30 M30 D30 C30",
        rows,
    )
    rows = []
    for horizon in (1, 10, 30):
        points = [r for r in data["predictions"] if r["horizon"] == horizon]
        changes = [r for r in points if r["actual"] != r["points"]["persistence"]]
        stable = [r for r in points if r["actual"] == r["points"]["persistence"]]
        projects = sorted({r["project"] for r in points})

        def error(point, arm):
            return abs(point["points"][arm] - point["actual"])

        def difference(records):
            return mean(error(r, "chronos") - error(r, "persistence") for r in records)

        omitted = [difference(r for r in points if r["project"] != p) for p in projects]
        rows.append(
            [
                horizon,
                len(changes),
                mean(error(r, "persistence") for r in changes),
                mean(error(r, "chronos") for r in changes),
                mean(error(r, "chronos") for r in stable),
                mean(difference(r for r in points if r["project"] == p) for p in projects),
                min(omitted),
                max(omitted),
            ]
        )
    table(
        "Post-hoc MAE by observed change and sensitivity of the Chronos minus Persistence gap to dropping one project",
        "Step Changed P-changed C-changed C-unchanged Macro-gap Min-gap Max-gap",
        rows,
    )
    table(
        "Identical ordered peer results on queries of registered snapshots",
        "Project Queries Build-sec Scan-ms Indexed-ms",
        [
            [
                r["project"],
                r["queries"],
                r["build_seconds"],
                1000 * r["direct_seconds"],
                1000 * r["indexed_seconds"],
            ]
            for r in receipt("lookup")["results"]
        ],
    )
    examples = defaultdict(list)
    for r in receipt("ownership")["examples"]:
        examples[r["task"], r["project"]].append(r)
    rows = []
    for (task, p), group in sorted(examples.items()):
        counts = []
        for a in ("baseline", "relative"):
            for truth in (True, False):
                counts.append(sum(r["scores"][a] >= 0.5 and r["label"] == truth for r in group))
        rows.append([task, p, len(group), sum(r["label"] for r in group), *counts])
    table(
        "Exploratory MLCQ project folds. FN and TN follow by subtraction",
        "Task Project N Positives Base-TP Base-FP Receiver-TP Receiver-FP",
        rows,
    )


if __name__ == "__main__":
    main()
