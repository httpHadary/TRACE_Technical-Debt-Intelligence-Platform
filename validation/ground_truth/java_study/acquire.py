"""Fetch pinned public Java source inputs without running project code."""

import argparse
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

from ..harness import read

HERE = Path(__file__).parent


def jobs(root, cases):
    for case in cases:
        for stage in ("before", "after"):
            revision = case[stage]
            project = case["project"]
            if case["scope"] == "changed":
                for path in sorted({site["path"] for site in case["sites"]}):
                    yield (
                        root / revision / path,
                        f"https://raw.githubusercontent.com/{project}/{revision}/{path}",
                    )
            else:
                yield root / (revision + ".tgz"), f"https://codeload.github.com/{project}/tar.gz/{revision}"


def fetch(job):
    file, url = job
    if file.exists():
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix(".part")
    with urlopen(url, timeout=120) as source, tmp.open("wb") as dest:
        shutil.copyfileobj(source, dest)
    tmp.replace(file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    with ThreadPoolExecutor(6) as pool:
        list(
            pool.map(
                fetch,
                jobs(
                    args.cache,
                    read(HERE / "migrations.json")
                    + read(HERE / "repairs.json")
                    + read(HERE / "wrappers.json"),
                ),
            )
        )
