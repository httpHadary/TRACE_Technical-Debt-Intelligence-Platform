"""
Test the CodeCharta pipeline.

    python test_pipeline.py                      # self-test, no internet needed
    python test_pipeline.py <repo_url> <branch>  # run on a real repository

The self-test needs git and ccsh. It builds a tiny Java repository with known
dependencies, runs the whole pipeline on it and checks the CSV.
"""

import csv
import logging
import subprocess
import sys
import tempfile
from pathlib import Path

from trace_codecharta import PipelineError, run_codecharta_pipeline

SAMPLE_FILES = {
    "src/main/java/com/demo/Shape.java":
        "package com.demo;\npublic interface Shape { double area(); }\n",
    "src/main/java/com/demo/Circle.java":
        "package com.demo;\n"
        "public class Circle implements Shape { public double area() { return 3.14; } }\n",
    "src/main/java/com/demo/Report.java":
        "package com.demo;\n"
        "public class Report { Circle circle = new Circle(); }\n",
    "src/test/java/com/demo/ReportTest.java":
        "package com.demo;\npublic class ReportTest { Report report; }\n",
}

failures = 0


def check(label: str, condition: bool) -> None:
    global failures
    failures += not condition
    print(f"  [{'PASS' if condition else 'FAIL'}] {label}")


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=test", "-c", "user.email=test@test", *args],
        check=True,
        capture_output=True,
    )


def read_rows(csv_path: str) -> list[dict[str, str]]:
    with open(csv_path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_edges(csv_path: str) -> dict[tuple[str, str], dict[str, str]]:
    """Rows keyed by class names; only safe for the small sample repository."""
    return {
        (Path(r["source_file"]).stem, Path(r["target_file"]).stem): r
        for r in read_rows(csv_path)
    }


def self_test() -> None:
    with tempfile.TemporaryDirectory() as temp:
        repo = Path(temp) / "sample.repo"
        for name, content in SAMPLE_FILES.items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        git(repo, "init")
        git(repo, "checkout", "-b", "feature/demo")
        git(repo, "add", "-A")
        git(repo, "commit", "-m", "sample")

        results = Path(temp) / "results"
        url = repo.as_uri()

        print("Normal run")
        csv_path = run_codecharta_pipeline(url, "feature/demo", results)
        expected_path = results.resolve() / "sample.repo/feature/demo/dependencies.csv"
        check("returns results/<repo>/<branch>/dependencies.csv", Path(csv_path) == expected_path)
        check("raw JSON is kept next to the CSV", Path(csv_path).with_name("dependencies.cc.json").is_file())

        rows = read_edges(csv_path)
        check("finds exactly the 2 expected dependencies",
              set(rows) == {("Circle", "Shape"), ("Report", "Circle")})
        check("Circle -> Shape is an implementation",
              rows.get(("Circle", "Shape"), {}).get("dependency_types") == "implementation")
        check("paths are repository-relative",
              rows.get(("Circle", "Shape"), {}).get("source_file") == "src/main/java/com/demo/Circle.java")

        print("include_tests=True")
        csv_path = run_codecharta_pipeline(url, "feature/demo", results, include_tests=True)
        check("test file dependency appears", ("ReportTest", "Report") in read_edges(csv_path))

        print("Wrong branch")
        before = Path(csv_path).read_bytes()
        try:
            run_codecharta_pipeline(url, "no-such-branch", results)
            check("raises PipelineError", False)
        except PipelineError as exc:
            check("raises PipelineError with git's reason", "no-such-branch" in str(exc))
        check("earlier results are untouched", Path(csv_path).read_bytes() == before)


def real_repository(repo_url: str, branch: str) -> None:
    csv_path = run_codecharta_pipeline(repo_url, branch)
    rows = read_rows(csv_path)
    print(f"\nCSV: {csv_path}\nRows: {len(rows)}")

    try:
        import pandas as pd
    except ImportError:
        for row in rows[:5]:
            print(f"  {row['source_file']} -> {row['target_file']} ({row['dependency_types']})")
    else:
        df = pd.read_csv(csv_path, keep_default_na=False)
        print(df.head().to_string())


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    try:
        if len(sys.argv) == 1:
            self_test()
            print("\nAll checks passed." if not failures else f"\n{failures} check(s) failed.")
            sys.exit(1 if failures else 0)
        elif len(sys.argv) == 3:
            real_repository(sys.argv[1], sys.argv[2])
        else:
            sys.exit(__doc__)
    except PipelineError as exc:
        sys.exit(f"Pipeline failed: {exc}")
