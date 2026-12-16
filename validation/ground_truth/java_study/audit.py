"""Independent checks for source exposure, wrapper labels and stale group identity."""

import argparse
import re
from hashlib import sha256
from pathlib import Path

from app.file_risk.java_review import review

from ..harness import read, write
from ..transfer.retrieve import parser_for
from .repairs import HERE, documents, targets


def changed_docs(c, cache, stage):
    if c["scope"] == "changed":
        return {s["path"]: (cache / c[stage] / s["path"]).read_bytes() for s in c["sites"]}
    return documents(c, stage, cache)


def java_wrappers(cache):
    parser = parser_for(".java")
    results = []
    for case in read(HERE / "wrappers.json"):
        files = {stage: changed_docs(case, cache, stage) for stage in ("before", "after")}
        for site in case["sites"]:
            path = site["path"]
            name = site["wrapper"]
            before, after = (files[stage][path] for stage in ("before", "after"))
            old = before.decode().split("\n")[site["before"] - 1].strip()
            new = after.decode().split("\n")[site["after"] - 1].strip()
            if old.replace("new " + name + "(", name + ".valueOf(") != new:
                raise ValueError(site)
            root = parser.parse(before).root_node
            position = before.split(b"\n")[site["before"] - 1].index(("new " + name + "(").encode())
            node = root.descendant_for_point_range(
                (site["before"] - 1, position), (site["before"] - 1, position + 2)
            )
            ancestors = []
            while node:
                ancestors.append(node.type)
                node = node.parent
            embedded = "string_literal" in ancestors
            kind = (
                "generated_text"
                if embedded
                else "constructor"
                if "object_creation_expression" in ancestors
                else "unknown"
            )
            if "block_comment" in ancestors or "line_comment" in ancestors:
                kind = "comment"
            results.append(dict(site, project=case["project"], partition=case["partition"], kind=kind))
    return results


def shingles(text):
    tokens = re.findall(rb"[a-zA-Z_$][\w$]*|\d+|[^\s]", text)
    return {tuple(tokens[i : i + 5]) for i in range(len(tokens) - 4)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    prior = set()
    for name in ["specialization", "transfer"]:
        prior.update(
            row["project"].lower() for row in read(HERE.parent / name / "evidence/smells.json")["selection"]
        )
    cases = {task: read(HERE / (task + ".json")) for task in ["repairs", "migrations", "wrappers"]}
    previous, held = set(), set()
    old_files, new_files = set(), set()
    old_spans, new_spans = [], []
    for task, panel in cases.items():
        for c in panel:
            test = c["partition"] == "evaluation"
            (held if test else previous).add(c["project"].lower())
            docs = changed_docs(c, args.cache, "before")
            (new_files if test else old_files).update(sha256(b).hexdigest() for b in docs.values())
            if task == "repairs":
                for anchor in targets(c, docs):
                    text = b"\n".join(docs[anchor["path"]].splitlines()[anchor["start"] - 1 : anchor["end"]])
                    (new_spans if test else old_spans).append((c["project"], shingles(text)))
    overlaps = []
    for project, span in new_spans:
        score, peer = max((len(span & other) / len(span | other), p) for p, other in old_spans)
        overlaps.append(dict(project=project, peer=peer, jaccard=score))
    residual = []
    for case in cases["repairs"]:
        receipt = read(HERE / "evidence" / (case["partition"] + ".json"))
        row = next(r for r in receipt["results"] if r["project"] == case["project"])
        arm = row["arms"]["statements"]
        if arm.get("same_group_after"):
            rows, _ = review(documents(case, "after", args.cache))
            group = next(g for g in rows if g["id"] == arm["match"]["id"])
            residual.append(dict(project=case["project"], sites=group["sites"]))
    write(
        args.out,
        dict(
            project_overlap=sorted(held & previous),
            prior_mlcq=sorted(held & prior),
            evaluation_projects=sorted(held),
            other_projects=sorted(previous),
            preimages=dict(
                earlier=len(old_files), evaluation=len(new_files), exact_overlap=len(old_files & new_files)
            ),
            nearest_intervals=overlaps,
            remaining_groups=residual,
            wrapper_units=java_wrappers(args.cache),
        ),
    )


if __name__ == "__main__":
    main()
