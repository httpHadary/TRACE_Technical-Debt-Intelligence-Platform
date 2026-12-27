"""Opt-in Java source review. Retrieve repeated statement sequences with both locations."""

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from math import log2

import tree_sitter_java
from tree_sitter import Language, Parser

COMMENTS = {"block_comment", "line_comment"}
METHODS = {"method_declaration", "constructor_declaration", "compact_constructor_declaration"}
BLOCKS = {"block", "constructor_body", "switch_block_statement_group"}
MAX_POSTINGS = 48
MIN_TOKENS = 12


@dataclass(frozen=True, slots=True)
class Statement:
    line: int
    end: int
    tokens: tuple
    shape: int


def atoms(node):
    """Keep constants, types, method selectors and field selectors spelling-sensitive."""
    stack = [node]
    while stack:
        part = stack.pop()
        if part.type in COMMENTS:
            continue
        if part.child_count and part.type not in {"string_literal", "character_literal"}:
            stack.extend(reversed(part.children))
            continue
        name = part.type == "identifier"
        if name and part.parent.type in {"method_invocation", "field_access", "method_reference"}:
            name = part == part.parent.child_by_field_name("object")
        yield (name, part.text)


def canonical(statements):
    names = {}
    for statement in statements:
        for name, value in statement.tokens:
            yield names.setdefault(value, len(names)) if name else value


def blocks(root, shapes, counts, markers):
    marker = re.compile(rb"\b(?:TODO|FIXME|HACK|XXX)\b", re.I)
    stack = [(root, None)]
    while stack:
        node, method = stack.pop()
        if node.type in METHODS:
            method = node.child_by_field_name("name")
            counts["methods"] += 1
            comment = node.prev_named_sibling
            if (
                method
                and comment
                and comment.type in COMMENTS
                and comment.end_point.row + 1 == node.start_point.row
                and marker.search(comment.text)
            ):
                markers[method.start_point.row + 1] = comment.start_point.row + 1
        if method and node.type in BLOCKS:
            if node.has_error:
                counts["broken_blocks"] += 1
            else:
                statements = []
                for child in node.named_children:
                    if child.type in COMMENTS or child.type == "switch_label":
                        continue
                    tokens = tuple(atoms(child))
                    shape = tuple(None if name else value for name, value in tokens)
                    statements.append(
                        Statement(
                            child.start_point.row + 1,
                            child.end_point.row + 1,
                            tokens,
                            shapes.setdefault(shape, len(shapes)),
                        )
                    )
                if statements:
                    yield method.text.decode(), method.start_point.row + 1, statements
        stack.extend((child, method) for child in reversed(node.named_children))


def align(left, right, a, b):
    """Maximal run of corresponding statements, with a bijective variable spelling map."""
    while a and b and left[a - 1].shape == right[b - 1].shape:
        a -= 1
        b -= 1
    length = 0
    while (
        a + length < len(left)
        and b + length < len(right)
        and left[a + length].shape == right[b + length].shape
    ):
        if left is right and a + length == b:
            break
        length += 1
    return a, b, length


def review(documents):
    parser = Parser(Language(tree_sitter_java.language()))
    counts = Counter()
    sequences, shapes, postings = [], {}, defaultdict(list)
    admissions = defaultdict(dict)
    for path, raw in sorted(documents.items()):
        if not path.endswith(".java"):
            continue
        counts["files"] += 1
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            counts["encoding_skips"] += 1
            continue
        root = parser.parse(raw).root_node
        counts["files_with_parse_errors"] += int(root.has_error)
        for name, line, statements in blocks(root, shapes, counts, admissions[path]):
            for pos, stmt in enumerate(statements):
                hits = postings[stmt.shape]
                if len(hits) <= MAX_POSTINGS:
                    hits.append((len(sequences), pos))
            sequences.append((path, name, line, statements))
    groups = defaultdict(set)
    frequencies = Counter(
        token
        for _, _, _, seq in sequences
        for statement in seq
        for name, token in statement.tokens
        if not name
    )
    total = sum(frequencies.values())
    covered = {}
    counts["blocks"] = len(sequences)
    counts["saturated_shapes"] = sum(len(hits) > MAX_POSTINGS for hits in postings.values())
    for i, (path, name, line, left) in enumerate(sequences):
        covered.clear()
        for x, statement in enumerate(left):
            hits = postings[statement.shape]
            if len(hits) > MAX_POSTINGS:
                continue
            for j, y in hits:
                if (i, x) >= (j, y) or covered.get((j, y - x), 0) > x:
                    continue
                peer, other, other_line, right = sequences[j]
                a, b, length = align(left, right, x, y)
                covered[j, y - x] = a + length
                first, second = left[a : a + length], right[b : b + length]
                if path == peer and first[0].line <= second[-1].end and second[0].line <= first[-1].end:
                    continue
                key = tuple(canonical(first))
                if len(key) < MIN_TOKENS or key != tuple(canonical(second)):
                    continue
                groups[key].update(
                    [
                        (path, name, line, first[0].line, first[-1].end),
                        (peer, other, other_line, second[0].line, second[-1].end),
                    ]
                )
    results = []
    for key, spans in groups.items():
        witnesses = []
        for path, name, line, start, end in sorted(spans):
            witnesses.append(
                dict(
                    path=path,
                    method=name,
                    declaration=line,
                    start=start,
                    end=end,
                    marker_line=admissions[path].get(line),
                )
            )
        identity = sha256(repr(key).encode()).hexdigest()
        information = sum(log2(total / frequencies[t]) for t in key if isinstance(t, bytes))
        results.append(
            dict(
                id=identity,
                tokens=len(key),
                sites=witnesses,
                reason="Repeated Java statements with consistent identifier substitution",
                review="Compare receiver types, side effects and exceptions before extracting shared code.",
                information=round(information, 4),
            )
        )
    return sorted(results, key=lambda row: (-row["tokens"], row["id"])), dict(counts)


def rank(rows, order="savings"):
    """Savings is repeated token volume beyond one occurrence. No effort conversion."""

    def priority(row):
        locations = row["sites"]
        marker = order == "markers" and any(site["marker_line"] for site in locations)
        same_method = len({(s["path"], s["declaration"]) for s in locations}) < len(locations)
        local = order == "within" and same_method
        volume = row["tokens"] * (len(locations) - 1)
        if order == "information":
            volume = row["information"] * log2(len(locations))
        return (not marker, not local, -volume, row["id"])

    return sorted(rows, key=priority)


def peers(rows, path, line):
    return [
        row for row in rows if any(s["path"] == path and s["start"] <= line <= s["end"] for s in row["sites"])
    ]


def main():
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--at", metavar="PATH:LINE", help="repository-relative Java cursor")
    parser.add_argument(
        "--order", choices=["length", "savings", "markers", "within", "information"], default="length"
    )
    args = parser.parse_args()
    files = {
        file.relative_to(args.root).as_posix(): file.read_bytes()
        for file in args.root.rglob("*.java")
        if file.is_file() and not file.is_symlink()
    }
    rows, counts = review(files)
    if args.order != "length":
        rows = rank(rows, args.order)
    if args.at:
        path, _, line = args.at.rpartition(":")
        rows = peers(rows, path, int(line))
    print(json.dumps(dict(coverage=counts, total=len(rows), candidates=rows[: args.limit]), indent=2))


if __name__ == "__main__":
    main()
