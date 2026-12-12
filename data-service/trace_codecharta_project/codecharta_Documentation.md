# CodeCharta Dependency Pipeline

Takes a Git repository URL and a branch, runs the CodeCharta dependency parser
(`ccsh dependencyparser`) and returns the path of a flat CSV with one row per
file-to-file dependency.

## Project layout

```
<project root>/
├── pyproject.toml
├── codecharta_Documentation.md
├── test_pipeline.py
└── trace_codecharta/
    ├── __init__.py
    ├── pipeline.py      # public function
    ├── runner.py        # git clone + ccsh
    └── transformer.py   # .cc.json -> CSV
```

## Setup

Requirements:

- Python 3.10+
- `git` on `PATH`
- **Java 22 or newer** (`java -version`), required by `ccsh`
- CodeCharta CLI. Tested with 2.4.0; the parser is marked experimental, so pin it:

```bash
npm install -g codecharta-analysis@2.4.0
pip install -e .        # run from the project root
python test_pipeline.py # should end with "All checks passed."
```

## Usage

```python
import pandas as pd
from trace_codecharta import run_codecharta_pipeline, PipelineError

try:
    csv_path = run_codecharta_pipeline("https://github.com/org/project.git", "main")
except PipelineError as error:
    print(error)          # includes the message from git or ccsh
    raise

df = pd.read_csv(csv_path, keep_default_na=False)
```

`keep_default_na=False` stops pandas turning empty cells, or names such as
`None` and `NA`, into `NaN`.

### Signature

```python
run_codecharta_pipeline(
    repo_url, branch, base_results_dir="results",
    *, include_tests=False, timeout_seconds=1800,
) -> str
```

| Parameter | Meaning |
| :--- | :--- |
| `repo_url` | HTTPS or SSH URL, or a local repository path. |
| `branch` | Branch or tag name. |
| `base_results_dir` | Output root. Relative paths start from the **caller's working directory**; pass an absolute path to keep all results in one place. |
| `include_tests` | Analyse test files too. CodeCharta excludes them by default. |
| `timeout_seconds` | Limit for the clone and for the scan, each. |

Private repositories must already be accessible through your Git credentials or
SSH key. The pipeline does not prompt for a username or password.

### Errors

- `ValueError`: empty URL or branch.
- `PipelineError`: missing tool, failed or timed-out clone or scan, or
  unexpected CodeCharta output.

## Output

`<base_results_dir>/<repo_name>/<branch>/`

- `dependencies.csv`
- `dependencies.cc.json`, the raw CodeCharta output

A branch with `/` becomes nested folders (`feature/login` ->
`feature/login/`). Both files are replaced only after a successful run.
Re-running the same repository and branch overwrites them, including runs with a
different `include_tests`. Repositories with the same name from different owners
share a folder, so give them different `base_results_dir` values.

## CSV schema

One row per directed pair `source_file -> target_file`. Self-references are
excluded. No dependencies gives a header-only CSV.

| Column | Type | Description |
| :--- | :--- | :--- |
| `source_file` | string | Repository-relative path of the dependent file. |
| `target_file` | string | Repository-relative path of the file depended on. |
| `dependency_types` | string | `\|`-separated categories, e.g. `usage`, `inheritance`, `implementation`; `unknown` if none. |
| `declaration_dependency_count` | int | Number of declaration-level dependencies between the two files. |
| `source_distinct_fan_out` | int | Distinct files `source_file` depends on. |
| `target_distinct_fan_in` | int | Distinct files depending on `target_file`. |
| `source_declarations` | string | `\|`-separated declarations in the source file. |
| `target_declarations` | string | `\|`-separated declarations referenced in the target. |
| `source_kinds` | string | `\|`-separated kinds, e.g. `class`, `interface`. |
| `target_kinds` | string | Same, for the target. |
| `is_cyclic_cc` | bool | CodeCharta flagged an underlying edge as cyclic. |
| `is_pointing_upwards` | bool | CodeCharta flagged an edge as pointing upwards in the levels it computes from the code (not a declared architecture). |

Fan-in and fan-out are repeated on every row of the same file. Deduplicate by
file before averaging them.

## Caveats for modelling

1. **Not a method-call graph.** The count is not a number of invocations.
2. **Declared types only.** Dependencies point to the referenced interface or
   superclass, not the runtime implementation.
3. **Java blind spots seen with 2.4.0:** a static import used by an unqualified
   call, a type used only as an array element (`T[]`), and a type used only in a
   cast produced no edge.
4. **Excluded files:** tests (unless `include_tests=True`), `.gitignore` matches,
   and build or resource folders such as `build`, `target` and `resources`.
5. **Cycles:** if a model depends on exact cycle membership, compute strongly
   connected components from the CSV (for example with NetworkX).
