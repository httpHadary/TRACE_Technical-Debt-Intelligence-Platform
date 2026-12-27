"""Reference locators based on reviewed Git records, independent of detectors."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.error import URLError
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from ..harness import digest, file_digest
from ..removal_evidence import ARTIFACTS, normalized
def comment_identity(text):
    lines = [line.strip().removeprefix("//").removeprefix("/*").removesuffix("*/").lstrip("* ")
             for line in text.splitlines()]
    return normalized(" ".join(lines))


def select_comments(workbook, per_project=8):
    from openpyxl import load_workbook

    if file_digest(workbook) != ARTIFACTS["sample-validation.xlsx"]:
        raise ValueError("The independently reviewed SATDBailiff workbook digest differs")
    book = load_workbook(workbook, read_only=True, data_only=True)
    grouped = defaultdict(list)
    try:
        rows = iter(book["sample"].values)
        columns = next(rows)
        for cells in rows:
            row = dict(zip(columns, cells))
            if row.get("res_commit") and row.get("project"):
                grouped[(row["project"].lower(), int(row["instance_id"]))].append(row)
    finally:
        book.close()
    by_project = defaultdict(list)
    for (project, instance), events in grouped.items():
        if len(events) != 2 or {row["resolution"] for row in events} != {"SATD_ADDED", "SATD_REMOVED"}:
            continue
        add, remove = sorted(events, key=lambda row: row["resolution"])
        path, note = add["res_file"], add["res_comment"]
        if (not isinstance(path, str) or not path.endswith(".java") or path != remove["initial_file"]
                or not isinstance(note, str) or not isinstance(remove["initial_comment"], str)
                or len(comment_identity(note).split()) < 3 or comment_identity(note) != comment_identity(remove["initial_comment"])
                or add["res_commit"] == remove["res_commit"]
                or any(not isinstance(row.get("evidence"), str)
                       or urlsplit(row["evidence"]).hostname != "github.com"
                       or urlsplit(row["evidence"]).path.lower() !=
                       f"/{project}/commit/{row['res_commit']}".lower() for row in events)):
            continue
        try:
            first, last = (float(add[key]) for key in ("res_line_start", "res_line_end"))
        except (KeyError, TypeError, ValueError):
            continue
        if not first.is_integer() or not last.is_integer() or not 0 <= first <= last:
            continue
        by_project[project].append(dict(id=f"{project}#{instance}", path=path, project=project,
                                       before=add["res_commit"], after=remove["res_commit"],
                                       start=int(first), end=int(last), text=note,
                                       class_name=add.get("res_class"), unit=add.get("res_method")))
    counts = {project: len(rows) for project, rows in sorted(by_project.items())}
    picked = [row for project, rows in sorted(by_project.items())
              for row in sorted(rows, key=lambda row: digest(["source-location-v1", row["id"]]))[:per_project]]
    return picked, counts


def acquire_comments(selection, cache):
    cache.mkdir(parents=True, exist_ok=True)

    def fetch(row):
        try:
            payload = []
            for stage in ("before", "after"):
                url = f"https://raw.githubusercontent.com/{row['project']}/{row[stage]}/{quote(row['path'], safe='/')}"
                local = cache / digest(url)
                if not local.exists():
                    with urlopen(url, timeout=20) as response:
                        local.write_bytes(response.read())
                payload.append((url, local.read_bytes().decode("utf-8"), file_digest(local)))
        except (OSError, URLError, UnicodeError) as exc:
            return {**row, "status": "SOURCE_UNAVAILABLE", "reason": type(exc).__name__}, None
        before, after = [item[1] for item in payload]
        anchor = comment_identity(row["text"])
        hits = []
        # Verify the workbook location in the source, reporting any indexing offset.
        for offset in (0, 1):
            begin, end = row["start"] + offset, row["end"] + offset
            if begin > 0 and comment_identity("\n".join(before.splitlines()[begin - 1:end])) == anchor:
                hits.append((begin, end, offset))
        provenance = [{"url": url, "sha256": hash_value} for url, _, hash_value in payload]
        if len(hits) != 1:
            return {**row, "status": "SOURCE_SPAN_UNVERIFIED", "provenance": provenance}, None
        start, end, offset = hits[0]
        width = end - start + 1
        lines = after.splitlines()
        if any(comment_identity("\n".join(lines[i:i + width])) == anchor for i in range(len(lines))):
            return {**row, "status": "TEXT_STILL_PRESENT", "provenance": provenance}, None
        return {**row, "status": "VERIFIED", "start": start, "end": end, "index_offset": offset,
                "provenance": provenance}, (before, after)

    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(fetch, selection))
