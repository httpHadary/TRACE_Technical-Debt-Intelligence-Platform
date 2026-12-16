"""Read-only JDK 17 migration evidence. Keep unresolved calls out of verified repairs."""

import argparse
import json
import subprocess
import shutil
from tempfile import TemporaryDirectory
from collections import defaultdict
from pathlib import Path

SCANNER = Path(__file__).with_name("JavaCalls.java")
RULE = "java.lang.Class.newInstance"
REPLACEMENT = "java.lang.reflect.Constructor.newInstance"


def scan(root, compiled=None):
    command = ["java", "-Xmx1024m"]
    command += ["-cp", str(compiled), "JavaCalls"] if compiled else ["--source", "17", str(SCANNER)]
    try:
        output = subprocess.run(
            [*command, str(root)], text=True, capture_output=True, check=True, timeout=180
        )
    except subprocess.CalledProcessError as error:
        if "jdk.compiler/com.sun.tools.javac.api.JavacTaskImpl.analyze" not in error.stderr:
            raise
        return isolate_failure(Path(root), compiled)
    calls, edges = [], defaultdict(int)
    coverage = None
    for row in output.stdout.splitlines():
        if row.startswith("STATUS\t"):
            coverage = dict(
                zip(("files", "calls", "unresolved", "errors"), map(int, row.split("\t")[1:]), strict=True)
            )
            continue
        kind, path, line, owner, method, status, target = row.split("\t")
        if kind != "CALL":
            raise ValueError("Unexpected compiler output")
        if target and target != path:
            edges[path, target] += 1
        if method in {"newInstance", "valueOf"} or status != "CURRENT":
            calls.append(dict(path=path, line=int(line), symbol=f"{owner}.{method}", status=status))
    if coverage is None:
        raise ValueError("Missing compiler coverage")
    return coverage, calls, edges


def isolate_failure(root, compiled):
    """Bisect javac attribution failures. Preserve paths, report all incomplete binding contexts."""
    paths = sorted(
        p.relative_to(root)
        for p in root.rglob("*.java")
        if p.is_file() and not p.is_symlink() and p.name != "module-info.java"
    )
    counts = dict(files=0, calls=0, unresolved=0, errors=0, compiler_failures=1, skipped=[])
    if len(paths) <= 128:
        counts["skipped"] = [str(path) for path in paths]
        return counts, [], {}
    calls, edges = [], {}
    middle = len(paths) // 2
    for batch in (paths[:middle], paths[middle:]):
        with TemporaryDirectory() as directory:
            for relative in batch:
                target = Path(directory) / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root / relative, target)
            stats, facts, links = scan(directory, compiled)
            for key, value in stats.items():
                counts[key] += value
            calls.extend(facts)
            edges.update(links)
    return counts, calls, edges


def findings(calls):
    for call in calls:
        if call["status"] == "CURRENT":
            continue
        advice = "Review the declaring API documentation and target JDK compatibility."
        if call["symbol"] == RULE:
            advice = (
                "Review getDeclaredConstructor().newInstance(). Check constructor accessibility, "
                "NoSuchMethodException and InvocationTargetException handling."
            )
        if call["symbol"] in {
            f"java.lang.{name}.<init>"
            for name in ("Byte", "Short", "Integer", "Long", "Float", "Double", "Boolean", "Character")
        }:
            advice = (
                "Review valueOf or primitive conversion. Check object identity, "
                "numeric conversions, nullability and overload selection."
            )
        yield dict(call, category="deprecated_api", review=advice)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    coverage, calls, edges = scan(args.root)
    print(
        json.dumps(
            dict(coverage=coverage, internal_call_edges=len(edges), findings=list(findings(calls))), indent=2
        )
    )
