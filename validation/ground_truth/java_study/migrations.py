"""Exact paired checks for maintainer-confirmed Class.newInstance migrations."""

import argparse
import re
import resource
import subprocess
import time
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from app.file_risk import java_migrations as api
from app.file_risk.actionable import analyze

from ..harness import digest, read, write
from ..predictive import classify_metrics
from .repairs import HERE, documents


def snapshot(case, cache, stage, compiled):
    if case["scope"] == "changed":
        docs = {s["path"]: (cache / case[stage] / s["path"]).read_bytes() for s in case["sites"]}
    else:
        docs = documents(case, stage, cache)
    boxing = "wrapper" in case["sites"][0]
    start = time.perf_counter()
    with TemporaryDirectory() as directory:
        for path, raw in docs.items():
            dest = Path(directory) / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        coverage, calls, edges = api.scan(directory, compiled)
    elapsed = time.perf_counter() - start
    findings = list(api.findings(calls))
    specific = [
        row
        for row in findings
        if (row["symbol"].endswith(".<init>") if boxing else row["symbol"] == api.RULE)
    ]
    traps = []
    if not boxing and stage == "before":
        for filename, raw in docs.items():
            if b"import javax.xml.parsers.DocumentBuilderFactory;" not in raw:
                continue
            for i, text in enumerate(raw.split(b"\n"), 1):
                if not re.search(rb"=\s*DocumentBuilderFactory\.newInstance\(\);", text):
                    continue
                matches = [c for c in calls if c["path"] == filename and c["line"] == i]
                traps.append(
                    dict(
                        path=filename,
                        line=i,
                        symbols=matches,
                        name_only=True,
                        constructor_filter=True,
                        compiler=any(c["symbol"] == api.RULE for c in matches),
                    )
                )
    sites = []
    for site in case["sites"]:
        path, line = site["path"], site[stage]
        source = docs[path].decode()
        prefix = "\n".join(source.split("\n")[:line])
        if boxing:
            name = site["wrapper"]
            symbol = "java.lang." + name
            old, new = symbol + ".<init>", symbol + ".valueOf"
            needle = "new " + name + "(" if stage == "before" else name + ".valueOf("
            simple = "new " + name + "(" in prefix.split("\n")[-1]
        else:
            old, new = api.RULE, api.REPLACEMENT
            needle = ".newInstance()"
            lexical = prefix.rsplit(needle, 1)[0]
            simple = not re.search(r"\.get(?:Declared)?Constructor\(\)\s*$", lexical)
        if needle not in prefix.split("\n")[-1]:
            raise ValueError(site)
        current = analyze(path, source)
        observed = [
            c
            for c in calls
            if c["path"] == path
            and c["line"] == line
            and (c["symbol"] in {old, new} or c["symbol"].endswith(".newInstance"))
        ]
        detected = any(c["symbol"] == old and c["status"] in {"DEPRECATED", "REMOVAL"} for c in observed)
        replacement = any(c["symbol"] == new and c["status"] == "CURRENT" for c in observed)
        sites.append(
            dict(
                path=path,
                line=line,
                symbols=observed,
                compiler=detected,
                constructor_filter=simple,
                name_only=simple if boxing else True,
                replacement=replacement,
                legacy_status=current["status"],
                legacy_at_line=[r["rule"] for r in current["findings"] if r["start"] == line],
            )
        )
    return dict(
        coverage=coverage,
        traps=traps,
        edges=len(edges),
        seconds=elapsed,
        sites=sites,
        all_deprecations=len(findings),
        specific=len(specific),
        source=digest({p: sha256(raw).hexdigest() for p, raw in docs.items()}),
    )


def metrics(results):
    pairs = [(a, b) for r in results for a, b in zip(r["before"]["sites"], r["after"]["sites"], strict=True)]
    scores = {}
    traps = [trap for row in results for trap in row["before"]["traps"]]
    for arm in ("name_only", "constructor_filter", "compiler"):
        scores[arm] = classify_metrics(
            [True, False] * len(pairs) + [False] * len(traps),
            [s[arm] for pair in pairs for s in pair] + [t[arm] for t in traps],
        )
    return dict(
        scores=scores,
        traps=len(traps),
        pairs=len(pairs),
        verified_transition=sum(a["compiler"] and b["replacement"] and not b["compiler"] for a, b in pairs),
        unresolved=sum(not site["symbols"] for pair in pairs for site in pair),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--wrappers", action="store_true")
    args = parser.parse_args()
    results = []
    grouped = defaultdict(list)
    with TemporaryDirectory() as compiled:
        subprocess.run(["javac", "--release", "17", "-proc:none", "-d", compiled, api.SCANNER], check=True)
        for case in read(HERE / ("wrappers.json" if args.wrappers else "migrations.json")):
            if (case["partition"] == "evaluation") != args.final:
                continue
            row = dict(project=case["project"], after_id=case["after"], partition=case["partition"])
            for stage in ("before", "after"):
                row[stage] = snapshot(case, args.cache, stage, compiled)
            results.append(row)
            grouped[case["project"]].append(row)
            m = metrics([row])
            print(case["project"], m["pairs"], m["verified_transition"], m["unresolved"], flush=True)
    write(
        args.out,
        dict(
            results=results,
            pooled=metrics(results),
            projects={p: metrics(group) for p, group in grouped.items()},
            compiler_max_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        ),
    )


if __name__ == "__main__":
    main()
