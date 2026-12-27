"""Rebuild selected Java results in a new directory, verify each against the archive."""

import argparse
import subprocess
import sys
from pathlib import Path

from ..harness import file_digest, read
from ..removal_evidence import ARTIFACTS, DATA_REVISION
from .acquire import fetch
from .calibration import HEADS, UPSTREAM
from .verify import HERE, compare, verify_seals

MAT = "42481f055c442df1d2bb8f4a3991ff0c9fc31c08"
DEV = "d39cbc5b8e99a3542151d24ff47c83d28b4846a2"


def checkout(cache, project):
    dest = cache / "repos" / project.split("/")[-1]
    if not dest.exists():
        subprocess.run(
            [
                "git",
                "clone",
                "--filter=blob:none",
                "--no-checkout",
                "--single-branch",
                f"https://github.com/{project}.git",
                str(dest),
            ],
            check=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("tasks", nargs="+", choices=["source", "history", "calibration", "satd", "ownership"])
    args = parser.parse_args()
    known = verify_seals()
    cache = args.cache.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)

    def run(name, *params):
        subprocess.run([sys.executable, "-m", __package__ + "." + name, *params], check=True)

    if "source" in args.tasks:
        archives = cache / "archives"
        run("acquire", archives)
        for split in ("development", "validation", "evaluation"):
            run("repairs", archives, out / (split + ".json"), split)
        for split, flags in [("validation", []), ("evaluation", ["--final"])]:
            run("migrations", archives, out / ("migration-" + split + ".json"), *flags)
            run("migrations", archives, out / ("wrapper-" + split + ".json"), "--wrappers", *flags)
        for name in ("dependencies", "audit", "localization", "lookup"):
            run(name, archives, out / (name + ".json"))
    if "history" in args.tasks:
        for c in read(HERE / "repairs.json"):
            checkout(cache, c["project"])
        run("history", cache / "repos", out / "history-validation.json")
        run("history", cache / "repos", out / "history-evaluation.json", "--final")
    if "calibration" in args.tasks:
        for name in HEADS:
            checkout(cache, "apache/commons-" + name)
        api = cache / "adjusted_remediation_effort.py"
        fetch(
            (
                api,
                f"https://raw.githubusercontent.com/httpHadary/TRACE_Technical-Debt-Intelligence-Platform/{DEV}/ai-service/app/architecture/{api.name}",
            )
        )
        if file_digest(api) != UPSTREAM:
            raise ValueError("Unexpected calibration code")
        run("calibration", cache, api, out / "calibration.json")
    if "satd" in args.tasks:
        from .admissions import TEST, TRAIN, VALIDATE

        mat = cache / "mat"
        for project in TRAIN + VALIDATE + TEST:
            for kind in ("data", "label"):
                path = mat / f"{kind}--{project}.txt"
                fetch((path, f"https://raw.githubusercontent.com/Naplues/MAT/{MAT}/dataset/{path.name}"))
        book = cache / "sample-validation.xlsx"
        fetch(
            (
                book,
                f"https://raw.githubusercontent.com/bbchristians/SATDBailiff-site/{DATA_REVISION}/data/{book.name}",
            )
        )
        if file_digest(book) != ARTIFACTS[book.name]:
            raise ValueError("Unexpected SATDBailiff workbook")
        run("admissions", mat, book, cache / "comments", out / "satd-validation.json")
        run("admissions", mat, book, cache / "comments", out / "satd-evaluation.json", "--final")
        run("marker_audit", mat, out / "markers.json")
    if "ownership" in args.tasks:
        from ..transfer.smells import fetch as sources

        rows = read(HERE.parent / "transfer/evidence/smells.json")["selection"]
        pending = [row for row in rows if row["status"] == "OBSERVED"]
        for _ in range(3):
            pending = [row for row, _ in sources(pending, cache / "mlcq") if row["status"] != "OBSERVED"]
            if not pending:
                break
        if pending:
            raise ValueError("Missing pinned Java smell sources " + ", ".join(str(row["id"]) for row in pending))
        run("ownership", cache / "mlcq", out / "ownership.json")
    print("Matched", compare(out, known), "replayed receipts")


if __name__ == "__main__":
    main()
