"""Check the frozen study, evidence integrity and any supplied Java replay receipts."""

import argparse
import gzip
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from ..harness import digest, file_digest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REVIEWED_DELTAS = {
    "ai-service/app/file_risk/java_migrations.py": "recovery.patch",
    "ai-service/app/satd/satd_service.py": "satd-upstream.patch",
}
# The original freeze is retained. These two helpers ship with their Java arms only.
JAVA_ONLY_ADAPTATIONS = {
    "ai-service/app/file_risk/actionable.py",
    "validation/ground_truth/transfer/retrieve.py",
}
VARIABLE = {
    "direct_seconds",
    "build_seconds",
    "indexed_seconds",
    "seconds",
    "wall_seconds",
    "preparation_seconds",
    "inference_seconds",
    "rss_kib",
    "max_rss_kib",
    "compiler_max_rss_kib",
}


def checksums(manifest):
    result = {}
    for line in manifest.read_text().splitlines():
        expected, path = line.split("  ", 1)
        if path in result or not (ROOT / path).resolve().is_relative_to(ROOT):
            raise ValueError(path)
        result[path] = expected
    return result


def verify_seals():
    initial = checksums(HERE / "initial.sha256")
    current = checksums(HERE / "seal.sha256")
    adapted = JAVA_ONLY_ADAPTATIONS | REVIEWED_DELTAS.keys()
    for path, expected in current.items():
        if file_digest(ROOT / path) != expected:
            raise ValueError("Changed study input or evidence " + path)
    for path, expected in initial.items():
        if path not in adapted and current.get(path) != expected:
            raise ValueError("Unexpected protocol change " + path)
    if not adapted <= current.keys():
        raise ValueError("Missing adapted study inputs")
    with TemporaryDirectory() as tmp:
        for path, patch in REVIEWED_DELTAS.items():
            prior = Path(tmp) / path
            prior.parent.mkdir(parents=True, exist_ok=True)
            prior.write_bytes((ROOT / path).read_bytes())
            subprocess.run(["git", "apply", "--reverse", str(HERE / patch)], cwd=tmp, check=True)
            if file_digest(prior) != initial[path]:
                raise ValueError(f"{patch} does not restore the frozen input {path}")
    return {Path(p).name for p in current if (ROOT / p).parent == HERE / "evidence"}


def stable(value):
    if isinstance(value, list):
        return [stable(item) for item in value]
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k not in VARIABLE}
    return value


def signature(path):
    data = path.read_bytes()
    return digest(stable(json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)))


def compare(directory, known):
    receipts = sorted(p for p in directory.iterdir() if p.is_file())
    if not receipts or directory.resolve() == (HERE / "evidence").resolve():
        raise ValueError("Supply a separate populated replay directory")
    for path in receipts:
        original = HERE / "evidence" / path.name
        if path.name not in known or path.samefile(original) or signature(path) != signature(original):
            raise ValueError("Unknown or different replay receipt " + path.name)
    return len(receipts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    known = verify_seals()
    print("Verified study files and", len(known), "archived receipts")
    if args.compare:
        print("Matched", compare(args.compare, known), "replayed receipts")
