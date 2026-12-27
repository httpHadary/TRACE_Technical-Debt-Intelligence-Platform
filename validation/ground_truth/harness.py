"""Shared receipt helpers for the Java validation suite."""
from hashlib import file_digest as hash_file, sha256
import json
import subprocess

def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def digest(value):
    return sha256(canonical(value)).hexdigest()


def file_digest(path):
    with path.open("rb") as source:
        return hash_file(source, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                               indent=2) + "\n", encoding="utf-8")


def command(*args, cwd=None, env=None, timeout=60, input_text=None):
    return subprocess.run(args, cwd=cwd, env=env, text=True, input=input_text, check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout).stdout.strip()


class Blocked(RuntimeError):
    """A known evidence or environment prerequisite is missing."""
