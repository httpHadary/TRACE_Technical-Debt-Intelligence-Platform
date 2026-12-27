"""PostgreSQL persistence for analysis stages and their collected data."""

import csv
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from pathlib import PurePosixPath

import psycopg

from .project_td_history import ProjectObservation


def _connect():
    return psycopg.connect(
        host=os.getenv("DB_HOST", "postgres"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "trace_db"),
        user=os.getenv("DB_USER", "trace_app"),
        password=os.environ["DB_PASSWORD"],
    )


def _stage(analysis_id: int, stage: str, status: str, message=None):
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE analysis_stages
               SET status = %s::stage_status,
                   started_at = CASE WHEN %s = 'RUNNING' THEN now() ELSE started_at END,
                   finished_at = CASE WHEN %s = 'RUNNING' THEN NULL
                                      WHEN %s IN ('COMPLETED','FAILED','SKIPPED') THEN now()
                                      ELSE finished_at END,
                   error_message = %s
               WHERE analysis_id = %s AND stage = %s::enum_analysis_stages AND attempt_number = 1""",
            (status, status, status, status, message, analysis_id, stage),
        )
        if status == "RUNNING":
            cur.execute("""UPDATE analyses SET status='RUNNING', current_stage=%s::enum_analysis_stages,
                         started_at=COALESCE(started_at, now()) WHERE analysis_id=%s""",
                        (stage, analysis_id))


def stage_started(analysis_id: int, stage: str):
    _stage(analysis_id, stage, "RUNNING")


def stage_completed(analysis_id: int, stage: str):
    _stage(analysis_id, stage, "COMPLETED")


def stage_failed(analysis_id: int, stage: str, message: str):
    _stage(analysis_id, stage, "FAILED", message[:1000])
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE analysis_stages
               SET status='SKIPPED', finished_at=now(), error_message=%s
               WHERE analysis_id=%s AND status='PENDING'""",
            (f"Not run because {stage} failed"[:1000], analysis_id),
        )
        cur.execute("UPDATE analyses SET status='FAILED', error_message=%s, finished_at=now() "
                    "WHERE analysis_id=%s AND status IN ('QUEUED','RUNNING')",
                    (message[:1000], analysis_id))


def stage_skipped(analysis_id: int, stage: str, reason: str):
    _stage(analysis_id, stage, "SKIPPED", reason[:1000])


def _number(value, kind):
    if value is None or value == "":
        return None
    try:
        if kind == "int":
            text = str(value).strip()
            return int(text) if re.fullmatch(r"[+-]?\d+", text) else int(float(text))
        return float(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _bool(value):
    if value is None:
        return False

    text = str(value).strip().lower()

    if text in {"true", "yes", "y", "t"}:
        return True

    if text in {"false", "no", "n", "f", ""}:
        return False

    try:
        return float(text) == 1.0
    except (TypeError, ValueError, OverflowError):
        return False


def _path(row):
    path = (row.get("path") or row.get("path_at_t0") or row.get("file") or "").strip()
    return path.removeprefix("./").lstrip("/")


def _latest_file_rows(path: str, through: str):
    latest = {}
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            if row.get("level", "file").strip().lower() != "file":
                continue
            week = (row.get("week") or "")[:10]
            if week and week > through:
                continue
            file_path = _path(row)
            if not file_path:
                continue
            if file_path not in latest or week >= latest[file_path].get("week", "")[:10]:
                latest[file_path] = row
    return latest


SONAR_FIELDS = {
    "bugs": "int", "vulnerabilities": "int", "code_smells": "int", "violations": "int",
    "blocker_violations": "int", "critical_violations": "int", "major_violations": "int",
    "minor_violations": "int", "info_violations": "int", "sqale_index": "int",
    "reliability_remediation_effort": "int", "security_remediation_effort": "int",
    "sqale_debt_ratio": "float", "sqale_rating": "int", "reliability_rating": "int",
    "security_rating": "int", "ncloc": "int", "lines": "int", "comment_lines": "int",
    "comment_lines_density": "float", "complexity": "int", "cognitive_complexity": "int",
    "duplicated_blocks": "int", "duplicated_lines": "int", "duplicated_lines_density": "float",
    "classes": "int", "functions": "int", "statements": "int",
}
CK_FIELDS = {
    "has_ck": "bool",
    "n_classes": "int",
    "wmc": "float",
    "dit": "float",
    "noc": "float",
    "cbo": "float",
    "rfc": "float",
    "lcom": "float",
    "lcom3": "float",
    "ca": "float",
    "ce": "float",
    "npm": "float",
    "loc": "float",
    "dam": "float",
    "moa": "float",
    "mfa": "float",
    "cam": "float",
    "ic": "float",
    "cbm": "float",
    "amc": "float",
    "max_cc": "float",
    "avg_cc": "float",
}

CK_SOURCE_COLUMNS = {
    "has_ck": "has_ck",
    "n_classes": "ck_n_classes",
    "wmc": "ck_WMC",
    "dit": "ck_DIT",
    "noc": "ck_NOC",
    "cbo": "ck_CBO",
    "rfc": "ck_RFC",
    "lcom": "ck_LCOM",
    "lcom3": "ck_LCOM3",
    "ca": "ck_Ca",
    "ce": "ck_Ce",
    "npm": "ck_NPM",
    "loc": "ck_LOC",
    "dam": "ck_DAM",
    "moa": "ck_MOA",
    "mfa": "ck_MFA",
    "cam": "ck_CAM",
    "ic": "ck_IC",
    "cbm": "ck_CBM",
    "amc": "ck_AMC",
    "max_cc": "ck_max_CC",
    "avg_cc": "ck_avg_CC",
}
HALSTEAD_FIELDS = {name: ("bool" if name in {"has_halstead", "parse_ok"} else
                          "int" if name in {"n1", "n2", "big_n1", "big_n2", "vocabulary", "length",
                                            "fn_count", "fn_complexity_max", "fn_cx_dist_1", "fn_cx_dist_2",
                                            "fn_cx_dist_4", "fn_cx_dist_6", "fn_cx_dist_8",
                                            "fn_cx_dist_10", "fn_cx_dist_12"} else "float")
                    for name in ("has_halstead", "parse_ok", "n1", "n2", "big_n1", "big_n2", "vocabulary",
                                 "length", "volume", "difficulty", "effort", "fn_count", "fn_complexity_max",
                                 "fn_complexity_mean", "fn_cx_dist_1", "fn_cx_dist_2", "fn_cx_dist_4",
                                 "fn_cx_dist_6", "fn_cx_dist_8", "fn_cx_dist_10", "fn_cx_dist_12")}
HALSTEAD_SOURCE_COLUMNS = {
    "has_halstead": "has_halstead",
    "parse_ok": "parse_ok",
    "n1": "halstead_n1",
    "n2": "halstead_n2",
    "big_n1": "halstead_N1",
    "big_n2": "halstead_N2",
    "vocabulary": "halstead_vocabulary",
    "length": "halstead_length",
    "volume": "halstead_volume",
    "difficulty": "halstead_difficulty",
    "effort": "halstead_effort",
    "fn_count": "fn_count",
    "fn_complexity_max": "fn_complexity_max",
    "fn_complexity_mean": "fn_complexity_mean",
    "fn_cx_dist_1": "fn_complexity_dist_1",
    "fn_cx_dist_2": "fn_complexity_dist_2",
    "fn_cx_dist_4": "fn_complexity_dist_4",
    "fn_cx_dist_6": "fn_complexity_dist_6",
    "fn_cx_dist_8": "fn_complexity_dist_8",
    "fn_cx_dist_10": "fn_complexity_dist_10",
    "fn_cx_dist_12": "fn_complexity_dist_12",
}
GIT_FIELDS = {name: "int" if name in {"commit_count", "lines_added", "lines_deleted", "code_churn",
                                        "contributors_count", "window_days", "commits_21d", "commits_30d",
                                        "commits_90d", "commits_180d", "lines_churned_21d", "lines_churned_30d",
                                        "lines_churned_90d", "lines_churned_180d", "major_author_commits"}
              else "float" for name in ("commit_count", "lines_added", "lines_deleted", "code_churn",
                                         "contributors_count", "window_days", "commits_21d", "commits_30d",
                                         "commits_90d", "commits_180d", "lines_churned_21d", "lines_churned_30d",
                                         "lines_churned_90d", "lines_churned_180d", "churn_slope_21d",
                                         "churn_slope_30d", "churn_slope_90d", "churn_slope_180d",
                                         "commit_acceleration", "churn_acceleration", "commit_burstiness_180d",
                                         "churn_burstiness_180d", "knowledge_fragmentation_180d", "major_author_commits")}


def _insert_metrics(cur, table, file_id, row, fields, source_columns=None):
    source_columns = source_columns or {}

    columns = ["analysis_file_id"]
    values = [file_id]

    for name, kind in fields.items():
        source_name = source_columns.get(name, name)
        raw = row.get(source_name)

        if raw is None or raw == "":
            continue

        value = _bool(raw) if kind == "bool" else _number(raw, kind)

        if value is not None:
            columns.append(name)
            values.append(value)

    names = ",".join(columns)
    placeholders = ",".join(["%s"] * len(values))
    updates = ",".join(
        f"{column}=EXCLUDED.{column}" for column in columns[1:]
    )

    cur.execute(
        f"INSERT INTO {table} ({names}) VALUES ({placeholders}) "
        f"ON CONFLICT (analysis_file_id) DO UPDATE SET "
        f"{updates or 'analysis_file_id=EXCLUDED.analysis_file_id'}",
        values,
    )


def persist_td_mart(analysis_id: int, repository_id: int, mart_path: str, through: str,
                    *, chronos_observations: list[dict] | None = None,
                    project_history: tuple[list[ProjectObservation], str] | None = None):
    rows = _latest_file_rows(mart_path, through)
    with _connect() as conn, conn.cursor() as cur:
        for path, row in rows.items():
            name = path.rsplit("/", 1)[-1]
            extension = name.rsplit(".", 1)[-1].lower() if "." in name else None
            language = {"java": "Java", "kt": "Kotlin", "py": "Python", "js": "JavaScript",
                        "ts": "TypeScript", "go": "Go", "cpp": "C++", "c": "C"}.get(extension)
            lineage = _number(row.get("lineage_id"), "int")
            age = _number(row.get("file_age_days"), "int")
            status = (row.get("lineage_status") or "").upper()
            if status not in {"NEW", "UNCHANGED", "MODIFIED", "RENAMED", "DELETED"}:
                status = None
            cur.execute("""INSERT INTO analysis_files
                (analysis_id, repository_id, path, file_name, file_extension, language,
                 is_package_info, lineage_id, lineage_status, file_age_days)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (analysis_id,path) DO UPDATE SET file_name=EXCLUDED.file_name,
                 file_extension=EXCLUDED.file_extension, language=EXCLUDED.language,
                 lineage_id=EXCLUDED.lineage_id, lineage_status=EXCLUDED.lineage_status,
                 file_age_days=EXCLUDED.file_age_days RETURNING file_id""",
                (analysis_id, repository_id, path, name, extension, language, name == "package-info.java",
                 lineage, status, age))
            file_id = cur.fetchone()[0]
            _insert_metrics(
                cur, "file_sonar_metrics", file_id, row, SONAR_FIELDS, {
                    name: f"sonar_{name}" for name in SONAR_FIELDS
                }
            )

            _insert_metrics(
                cur, "file_ck_metrics", file_id, row, CK_FIELDS, CK_SOURCE_COLUMNS
            )

            _insert_metrics(
                cur, "file_halstead_metrics", file_id, row,
                HALSTEAD_FIELDS, HALSTEAD_SOURCE_COLUMNS
            )

            _insert_metrics(
                cur, "file_git_metrics", file_id, row, GIT_FIELDS, {
                    name: f"git_{name}" for name in GIT_FIELDS
                }
            )
        cur.execute("""INSERT INTO analysis_summaries
             (analysis_id,total_files_analyzed,total_td_minutes,project_ncloc,calculated_at)
             SELECT %s, count(*), COALESCE(sum(s.total_principal),0), COALESCE(sum(s.ncloc),0), now()
             FROM analysis_files f LEFT JOIN file_sonar_metrics s ON s.analysis_file_id=f.file_id
             WHERE f.analysis_id=%s ON CONFLICT (analysis_id) DO UPDATE SET
             total_files_analyzed=EXCLUDED.total_files_analyzed,total_td_minutes=EXCLUDED.total_td_minutes,
             project_ncloc=EXCLUDED.project_ncloc,calculated_at=now()""", (analysis_id, analysis_id))
        if chronos_observations is not None:
            cur.execute(
                """INSERT INTO analysis_chronos_inputs (analysis_id, observations)
                   VALUES (%s,%s::jsonb)
                   ON CONFLICT (analysis_id) DO UPDATE
                   SET observations=EXCLUDED.observations, available_at=EXCLUDED.available_at
                   WHERE analysis_chronos_inputs.observations IS DISTINCT FROM EXCLUDED.observations""",
                (analysis_id, json.dumps(chronos_observations, allow_nan=False)),
            )
        if project_history is not None:
            observations, domain = project_history
            origin = observations[-1]
            cur.execute(
                """SELECT commit_date FROM analyses
                   WHERE analysis_id=%s AND repository_id=%s AND lower(commit_sha)=%s
                   FOR NO KEY UPDATE""",
                (analysis_id, repository_id, origin.revision),
            )
            selected = cur.fetchone()
            if selected is None:
                raise ValueError("Pinned TD Mart origin does not match the selected analysis")
            current_time = selected[0].astimezone(timezone.utc) if selected[0] is not None else None
            cur.execute("DELETE FROM analysis_project_td_history WHERE analysis_id=%s", (analysis_id,))
            cur.executemany(
                """INSERT INTO analysis_project_td_history
                   (analysis_id, revision, revision_index, sampled_week, observed_at, domain_id,
                    maintainability, reliability, security)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                [
                    (analysis_id, row.revision, index, row.week,
                     current_time if row.revision == origin.revision and current_time and current_time.date() == origin.week
                     else datetime.combine(row.week, datetime.min.time(), tzinfo=timezone.utc),
                     domain, *row.components)
                    for index, row in enumerate(observations)
                ],
            )
    return len(rows)


def load_chronos_observations(analysis_id: int):
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT observations, available_at FROM analysis_chronos_inputs
               WHERE analysis_id=%s AND available_at <= statement_timestamp()""",
            (analysis_id,),
        )
        return cur.fetchone()


def load_project_td_history(analysis_id: int, repository_id: int, branch: str):
    """Read the pinned project series, or the legacy distinct-analysis history."""
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT h.revision, h.observed_at, h.domain_id, h.maintainability, h.reliability, h.security
               FROM analysis_project_td_history h JOIN analyses a USING (analysis_id)
               WHERE a.analysis_id=%s AND a.repository_id=%s AND a.branch=%s
               ORDER BY h.revision_index""",
            (analysis_id, repository_id, branch),
        )
        project_rows = cur.fetchall()
        if project_rows:
            return [
                {"analysis_id": analysis_id, "revision": sha, "commit_date": observed_at, "domain_id": domain,
                 "components": {"maintainability": maintainability, "reliability": reliability, "security": security}}
                for sha, observed_at, domain, maintainability, reliability, security in project_rows
            ]
        cur.execute(
            """SELECT a.analysis_id, a.commit_sha, a.commit_date,
                      SUM(v.sqale_index), SUM(v.reliability_remediation_effort),
                      SUM(v.security_remediation_effort), COUNT(v.sqale_index)
               FROM analyses a
               JOIN vw_td_mart_findings v ON v.analysis_id=a.analysis_id
               WHERE a.repository_id=%s AND a.branch=%s AND a.analysis_id<=%s
                 AND a.commit_date IS NOT NULL
                 AND (a.status='COMPLETED' OR a.analysis_id=%s)
               GROUP BY a.analysis_id, a.commit_sha, a.commit_date
               HAVING COUNT(v.sqale_index)>0
               ORDER BY a.commit_date, a.analysis_id""",
            (repository_id, branch, analysis_id, analysis_id),
        )
        rows = cur.fetchall()
    # Repeated analyses of one commit are not distinct revision steps. Prefer
    # the latest run's persisted snapshot for that immutable revision.
    by_revision = {}
    for run_id, sha, committed, maintainability, reliability, security, measured_files in rows:
        by_revision[str(sha).lower()] = {
            "analysis_id": run_id, "revision": str(sha).lower(), "commit_date": committed,
            "components": {
                "maintainability": float(maintainability),
                "reliability": float(reliability),
                "security": float(security),
            },
            "measured_files": measured_files,
        }
    return sorted(by_revision.values(), key=lambda row: (row["commit_date"], row["analysis_id"]))


def persist_dependencies(analysis_id: int, repository_id: int, csv_path: str):
    dependencies = []
    paths = set()
    with Path(csv_path).open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            source, target = (row.get("source_file") or "").strip(), (row.get("target_file") or "").strip()
            if not source or not target or source == target:
                continue
            paths.update((source, target))
            dependencies.append(row)
    with _connect() as conn, conn.cursor() as cur:
        file_ids = {}
        for path in paths:
            name = path.rsplit("/", 1)[-1]
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else None
            cur.execute("""INSERT INTO analysis_files
                (analysis_id,repository_id,path,file_name,file_extension)
                VALUES (%s,%s,%s,%s,%s) ON CONFLICT (analysis_id,path) DO UPDATE SET path=EXCLUDED.path
                RETURNING file_id""", (analysis_id, repository_id, path, name, ext))
            file_ids[path] = cur.fetchone()[0]
        for row in dependencies:
            source, target = row["source_file"].strip(), row["target_file"].strip()
            def split(key):
                return [x for x in (row.get(key) or "").split("|") if x]
            cur.execute("""INSERT INTO file_dependencies
                (analysis_id,from_file_id,to_file_id,dependency_count,dependency_types,
                 source_declarations,target_declarations,source_kinds,target_kinds,is_cyclic_cc,is_pointing_upwards)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (analysis_id,from_file_id,to_file_id) DO UPDATE SET
                 dependency_count=EXCLUDED.dependency_count,dependency_types=EXCLUDED.dependency_types,
                 source_declarations=EXCLUDED.source_declarations,target_declarations=EXCLUDED.target_declarations,
                 source_kinds=EXCLUDED.source_kinds,target_kinds=EXCLUDED.target_kinds,
                 is_cyclic_cc=EXCLUDED.is_cyclic_cc,is_pointing_upwards=EXCLUDED.is_pointing_upwards""",
                (analysis_id, file_ids[source], file_ids[target],
                 max(1, _number(row.get("declaration_dependency_count"), "int") or 1),
                 sorted({kind if kind in {"usage", "inheritance", "implementation"} else "unknown"
                         for kind in split("dependency_types")}) or ["unknown"], split("source_declarations"),
                 split("target_declarations"), split("source_kinds"), split("target_kinds"),
                 _bool(row.get("is_cyclic_cc")), _bool(row.get("is_pointing_upwards"))))
        cur.execute("""INSERT INTO file_architecture_metrics(analysis_file_id,outgoing_dependencies,incoming_dependencies)
             SELECT f.file_id, count(DISTINCT d1.dependency_id), count(DISTINCT d2.dependency_id)
             FROM analysis_files f
             LEFT JOIN file_dependencies d1 ON d1.analysis_id=%s AND d1.from_file_id=f.file_id
             LEFT JOIN file_dependencies d2 ON d2.analysis_id=%s AND d2.to_file_id=f.file_id
             WHERE f.analysis_id=%s GROUP BY f.file_id
             ON CONFLICT(analysis_file_id) DO UPDATE SET outgoing_dependencies=EXCLUDED.outgoing_dependencies,
             incoming_dependencies=EXCLUDED.incoming_dependencies""", (analysis_id, analysis_id, analysis_id))
        cur.execute("""INSERT INTO analysis_summaries
             (analysis_id,total_files_analyzed,dependency_edges,avg_dependencies_per_file,files_in_cycles,calculated_at)
             VALUES (%s,(SELECT count(*) FROM analysis_files WHERE analysis_id=%s),%s,
             (SELECT avg(m.outgoing_dependencies)::numeric FROM file_architecture_metrics m
              JOIN analysis_files f ON f.file_id=m.analysis_file_id WHERE f.analysis_id=%s),
             (SELECT count(DISTINCT f.file_id) FROM analysis_files f JOIN file_dependencies d
              ON d.analysis_id=%s AND (d.from_file_id=f.file_id OR d.to_file_id=f.file_id)
              WHERE f.analysis_id=%s AND d.is_cyclic_cc),now())
             ON CONFLICT (analysis_id) DO UPDATE SET
             total_files_analyzed=EXCLUDED.total_files_analyzed,dependency_edges=EXCLUDED.dependency_edges,
             avg_dependencies_per_file=EXCLUDED.avg_dependencies_per_file,
             files_in_cycles=EXCLUDED.files_in_cycles,calculated_at=now()""",
                    (analysis_id, analysis_id, len(dependencies), analysis_id, analysis_id, analysis_id))
    return len(dependencies)


def persist_dependency_cochange(analysis_id: int, repo_path: Path, commit_sha: str,
                                window_days: int = 180):
    """Persist same-window Git commit and co-change counts for dependency edges."""
    if window_days <= 0:
        raise ValueError("Co-change window must be a positive number of days")
    repo_path = repo_path.resolve()
    committed = subprocess.run(
        ["git", "-c", f"safe.directory={repo_path}", "-C", str(repo_path),
         "show", "-s", "--format=%cI", commit_sha],
        check=True, capture_output=True, text=True, timeout=30,
    ).stdout.strip()
    commit_time = datetime.fromisoformat(committed.replace("Z", "+00:00"))
    cutoff = (commit_time.astimezone(timezone.utc) - timedelta(days=window_days)).isoformat()
    log = subprocess.run(
        ["git", "-c", "safe.directory=" + str(repo_path), "-c", "core.quotepath=false",
         "-C", str(repo_path), "log", f"--since={cutoff}", f"--until={commit_time.isoformat()}",
         "--format=%x1e", "--name-only", "-z", commit_sha],
        check=True, capture_output=True, timeout=600,
    ).stdout

    with _connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT file_id,path FROM analysis_files WHERE analysis_id=%s", (analysis_id,))
        file_ids = {path.replace("\\", "/"): file_id for file_id, path in cur.fetchall()}
        cur.execute("SELECT from_file_id,to_file_id FROM file_dependencies WHERE analysis_id=%s",
                    (analysis_id,))
        adjacency = {}
        for source, target in cur.fetchall():
            adjacency.setdefault(source, set()).add(target)
            adjacency.setdefault(target, set()).add(source)

        counts = {file_id: 0 for file_id in file_ids.values()}
        pair_counts = {}
        # Each record starts with Git's record separator; NUL separates paths,
        # so spaces and unusual path characters are preserved.
        for record in log.split(b"\x1e"):
            touched = set()
            for raw_path in record.split(b"\0"):
                path = raw_path.decode("utf-8", errors="surrogateescape").strip("\r\n")
                if path in file_ids:
                    touched.add(file_ids[path])
            for file_id in touched:
                counts[file_id] += 1
            for source in touched:
                for target in adjacency.get(source, ()):
                    if target in touched and source < target:
                        pair = (min(source, target), max(source, target))
                        pair_counts[pair] = pair_counts.get(pair, 0) + 1

        cur.execute("DELETE FROM file_cochange WHERE analysis_id=%s", (analysis_id,))
        cur.execute("DELETE FROM file_commit_counts WHERE analysis_file_id IN "
                    "(SELECT file_id FROM analysis_files WHERE analysis_id=%s)", (analysis_id,))
        cur.executemany(
            "INSERT INTO file_commit_counts (analysis_file_id,commits_in_window,window_days) VALUES (%s,%s,%s)",
            [(file_id, count, window_days) for file_id, count in counts.items()],
        )
        cur.executemany(
            "INSERT INTO file_cochange (analysis_id,file_a_id,file_b_id,cochange_count) VALUES (%s,%s,%s,%s)",
            [(analysis_id, a, b, count) for (a, b), count in pair_counts.items() if count > 0],
        )
    return {"files": len(counts), "dependencyPairs": len(pair_counts), "windowDays": window_days}


def persist_satd(analysis_id: int, repository_id: int, evidence: list[dict], model_version: str):
    """Persist positive SATD evidence idempotently for one analysis."""
    candidates = []
    allowed_types = {"DESIGN", "REQUIREMENT", "DEFECT", "TEST", "DOCUMENTATION"}
    for record in evidence:
        classification = record.get("classification") or {}
        if classification.get("label") != "SATD":
            continue
        path = str(record.get("file_path") or "").replace("\\", "/").strip()
        if not path or path.startswith("/") or ".." in PurePosixPath(path).parts:
            raise ValueError("SATD evidence contains an invalid repository file path")
        satd_type = classification.get("category")
        if satd_type not in allowed_types:
            raise ValueError("SATD evidence contains an unsupported category")
        candidates.append((path, record, classification, satd_type))

    with _connect() as conn, conn.cursor() as cur:
        # A retry replaces this run's detections atomically instead of duplicating them.
        cur.execute("DELETE FROM satd_comments WHERE analysis_id=%s", (analysis_id,))
        for path, record, classification, satd_type in candidates:
            name = path.rsplit("/", 1)[-1]
            extension = name.rsplit(".", 1)[-1].lower() if "." in name else None
            cur.execute("""INSERT INTO analysis_files
                (analysis_id, repository_id, path, file_name, file_extension, language,
                 is_package_info)
                VALUES (%s,%s,%s,%s,%s,'Java',%s)
                ON CONFLICT (analysis_id,path) DO UPDATE SET path=EXCLUDED.path
                RETURNING file_id""",
                (analysis_id, repository_id, path, name, extension,
                 name == "package-info.java"))
            file_id = cur.fetchone()[0]
            cur.execute("""INSERT INTO satd_comments
                (analysis_id, analysis_file_id, line_start, line_end, comment_text,
                 satd_type, confidence, model_version)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (analysis_id, file_id, record.get("line_start"), record.get("line_end"),
                 record["comment"], satd_type, classification.get("score"), model_version))
        cur.execute("""INSERT INTO analysis_summaries (analysis_id,total_satd,calculated_at)
            VALUES (%s,%s,now()) ON CONFLICT (analysis_id) DO UPDATE SET
            total_satd=EXCLUDED.total_satd,calculated_at=now()""",
                    (analysis_id, len(candidates)))
    return len(candidates)


def persist_file_risk(analysis_id: int, repository_id: int, bundle: dict):
    """Persist the immutable file-risk manifest and each evidence-bound file result."""
    manifest = bundle["manifest"]
    files = bundle["files"]
    if manifest.get("schema_version") != "file-risk.v1" or manifest.get("status") != "COMPLETE":
        raise ValueError("Invalid file-risk bundle manifest")
    if manifest.get("file_count") != len(files):
        raise ValueError("File-risk bundle file count does not match its manifest")
    json.dumps(manifest, allow_nan=False)
    json.dumps(bundle["source"], allow_nan=False)

    with _connect() as conn, conn.cursor() as cur:
        cur.execute("""INSERT INTO file_risk_bundles
            (bundle_id,schema_version,heuristic_version,source,model,file_count)
            VALUES (%s,%s,%s,%s::jsonb,%s::jsonb,%s)
            ON CONFLICT (bundle_id) DO NOTHING""",
            (manifest["bundle_id"], manifest["schema_version"], manifest["heuristic"],
             json.dumps(bundle["source"], allow_nan=False),
             json.dumps(manifest["model"], allow_nan=False), len(files)))
        cur.execute("""INSERT INTO analysis_file_risk_runs (analysis_id,bundle_id,file_count)
            VALUES (%s,%s,%s) ON CONFLICT (analysis_id) DO UPDATE SET
            bundle_id=EXCLUDED.bundle_id,file_count=EXCLUDED.file_count,calculated_at=now()""",
                    (analysis_id, manifest["bundle_id"], len(files)))
        cur.execute("DELETE FROM analysis_file_risk WHERE analysis_id=%s", (analysis_id,))
        for record in files:
            path = record["path"]
            name = path.rsplit("/", 1)[-1]
            extension = name.rsplit(".", 1)[-1].lower() if "." in name else None
            cur.execute("""INSERT INTO analysis_files
                (analysis_id,repository_id,path,file_name,file_extension,language)
                VALUES (%s,%s,%s,%s,%s,%s)
                ON CONFLICT (analysis_id,path) DO UPDATE SET path=EXCLUDED.path
                RETURNING file_id""",
                (analysis_id, repository_id, path, name, extension, record.get("language")))
            file_id = cur.fetchone()[0]
            cur.execute("""INSERT INTO analysis_file_risk
                (analysis_id,analysis_file_id,bundle_id,priority_level,priority_status,
                 evidence_status,model_status,result)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb)
                ON CONFLICT (analysis_id,analysis_file_id) DO UPDATE SET
                  bundle_id=EXCLUDED.bundle_id,priority_level=EXCLUDED.priority_level,
                  priority_status=EXCLUDED.priority_status,evidence_status=EXCLUDED.evidence_status,
                  model_status=EXCLUDED.model_status,result=EXCLUDED.result""",
                (analysis_id, file_id, manifest["bundle_id"],
                 record.get("priority", {}).get("level"), record.get("priority", {}).get("status"),
                 record.get("evidence", {}).get("status"), record.get("ai", {}).get("status"),
                 json.dumps(record, allow_nan=False)))
        return len(files)


def analysis_completed(analysis_id: int):
    with _connect() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE analyses
               SET status='COMPLETED',
                   current_stage=NULL,
                   error_message=NULL,
                   finished_at=now()
               WHERE analysis_id=%s AND status='RUNNING'""",
            (analysis_id,),
        )


def persist_td_forecasts(analysis_id: int, repository_id: int, forecasts: list[dict],
                         model_version: str, bundle_id: str):
    """Persist repository forecasts and the corresponding file persistence baselines."""
    file_forecast_count = 0
    with _connect() as conn, conn.cursor() as cur:
        if forecasts:
            cur.execute(
                "SELECT analysis_id FROM analyses WHERE analysis_id=%s FOR NO KEY UPDATE", (analysis_id,),
            )
            cur.execute(
                """DELETE FROM repository_td_forecasts
                   WHERE analysis_id=%s AND repository_id=%s AND target=%s
                     AND NOT (forecast_key = ANY(%s))""",
                (analysis_id, repository_id, forecasts[0]["target"], [row["forecast_id"] for row in forecasts]),
            )
        for forecast in forecasts:
            cur.execute(
                """INSERT INTO repository_td_forecasts
                   (analysis_id, repository_id, bundle_id, forecast_key, model_version, target,
                    origin_revision, origin_utc, origin_revision_index, horizon_unit, horizon,
                    endpoint_revision_index, endpoint_utc, origin_stock_minutes,
                    predicted_td_minutes, predicted_change_minutes, interval_lower,
                    interval_upper, forecast_status, unavailable_reason, result)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s::timestamptz,%s,%s,%s,%s,%s::timestamptz,%s,
                           %s,%s,%s,%s,%s,%s,%s::jsonb)
                   ON CONFLICT (analysis_id, forecast_key) DO UPDATE SET
                    bundle_id=EXCLUDED.bundle_id, model_version=EXCLUDED.model_version,
                    target=EXCLUDED.target,
                    origin_revision=EXCLUDED.origin_revision, origin_utc=EXCLUDED.origin_utc,
                    origin_revision_index=EXCLUDED.origin_revision_index,
                    horizon_unit=EXCLUDED.horizon_unit, horizon=EXCLUDED.horizon,
                    endpoint_revision_index=EXCLUDED.endpoint_revision_index,
                    endpoint_utc=EXCLUDED.endpoint_utc, origin_stock_minutes=EXCLUDED.origin_stock_minutes,
                    predicted_td_minutes=EXCLUDED.predicted_td_minutes,
                    predicted_change_minutes=EXCLUDED.predicted_change_minutes,
                    interval_lower=EXCLUDED.interval_lower, interval_upper=EXCLUDED.interval_upper,
                    forecast_status=EXCLUDED.forecast_status, unavailable_reason=EXCLUDED.unavailable_reason,
                    result=EXCLUDED.result""",
                (analysis_id, repository_id, bundle_id, forecast["forecast_id"],
                 forecast.get("model_version", model_version),
                 forecast["target"], forecast["origin_revision"], forecast["origin_utc"],
                 forecast["origin_revision_index"], forecast["horizon_unit"], forecast["horizon"],
                 forecast["endpoint_revision_index"], forecast["endpoint_utc"],
                 forecast["origin_stock_minutes"], forecast["prediction_minutes"],
                 forecast["predicted_change_minutes"], forecast["interval_lower"],
                 forecast["interval_upper"], forecast["status"], forecast["unavailable_reason"],
                 json.dumps(forecast, allow_nan=False)))
            # Reuse the forecast clock, but each file has its own measured stock.
            # Missing Sonar measurements (e.g. dependency-only files) stay unknown.
            cur.execute(
                """INSERT INTO td_forecasts
                   (analysis_id, analysis_file_id, ai_model_version, horizon_unit, horizon,
                    endpoint_revision_index, endpoint_utc, origin_stock_minutes,
                    predicted_td_minutes, predicted_change_minutes, forecast_status,
                    unavailable_reason)
                   SELECT f.analysis_id, f.file_id, 'persistence-v1', %s, %s, %s, %s,
                          CASE WHEN s.total_principal >= 0 THEN s.total_principal END,
                          CASE WHEN s.total_principal >= 0 THEN s.total_principal END,
                          CASE WHEN s.total_principal >= 0 THEN 0 END,
                          CASE WHEN s.total_principal >= 0 THEN 'AVAILABLE' ELSE 'UNAVAILABLE' END,
                          CASE WHEN s.total_principal IS NULL THEN 'MISSING_FILE_TD_MEASUREMENT'
                               WHEN s.total_principal < 0 THEN 'INVALID_FILE_TD_MEASUREMENT' END
                   FROM analysis_files f
                   LEFT JOIN file_sonar_metrics s ON s.analysis_file_id = f.file_id
                   WHERE f.analysis_id = %s AND f.repository_id = %s
                   ON CONFLICT (analysis_id, analysis_file_id, ai_model_version, horizon_unit, horizon)
                   DO UPDATE SET endpoint_revision_index=EXCLUDED.endpoint_revision_index,
                    endpoint_utc=EXCLUDED.endpoint_utc, origin_stock_minutes=EXCLUDED.origin_stock_minutes,
                    predicted_td_minutes=EXCLUDED.predicted_td_minutes,
                    predicted_change_minutes=EXCLUDED.predicted_change_minutes,
                    forecast_status=EXCLUDED.forecast_status, unavailable_reason=EXCLUDED.unavailable_reason,
                    generated_at=now()""",
                (forecast["horizon_unit"], forecast["horizon"], forecast["endpoint_revision_index"],
                 forecast["endpoint_utc"], analysis_id, repository_id))
            file_forecast_count += cur.rowcount
    return len(forecasts), file_forecast_count


def persist_final_assessment(analysis_id: int, trigger: dict) -> dict:
    """Build and persist the versioned, database-backed final assessment."""

    with _connect() as conn, conn.cursor() as cur:
        # 1. File population and metric coverage.
        cur.execute("""
            WITH population AS (
                SELECT
                    file_id,
                    path,
                    language,
                    CASE
                        WHEN path ~ '(^|/)src/main/java/'
                          OR path ~ '(^|/)src/java/'
                        THEN 'production'
                        WHEN path ~ '(^|/)src/test/'
                        THEN 'tests'
                        WHEN path ~ '(^|/)src/main/example/'
                        THEN 'examples'
                        ELSE 'other'
                    END AS scope
                FROM analysis_files
                WHERE analysis_id = %s
            )
            SELECT
                COUNT(*) AS discovered,
                COUNT(*) FILTER (WHERE scope = 'production') AS production,
                COUNT(*) FILTER (WHERE scope = 'tests') AS tests,
                COUNT(*) FILTER (WHERE scope = 'examples') AS examples,
                COUNT(*) FILTER (WHERE scope = 'other') AS other,
                COALESCE(
                    jsonb_object_agg(language, language_count)
                    FILTER (WHERE language IS NOT NULL),
                    '{}'::jsonb
                ) AS languages
            FROM (
                SELECT
                    p.*,
                    COUNT(*) OVER (PARTITION BY language) AS language_count
                FROM population p
            ) x
        """, (analysis_id,))
        scope_row = cur.fetchone()

        discovered, production, tests, examples, other, languages = scope_row

        # 2. Coverage across the production-file population.
        cur.execute("""
            WITH production AS (
                SELECT file_id
                FROM analysis_files
                WHERE analysis_id = %s
                  AND (
                      path ~ '(^|/)src/main/java/'
                      OR path ~ '(^|/)src/java/'
                  )
            )
            SELECT
                COUNT(*),
                COUNT(s.analysis_file_id),
                COUNT(c.analysis_file_id),
                COUNT(c.analysis_file_id) FILTER (WHERE c.has_ck IS TRUE),
                COUNT(h.analysis_file_id),
                COUNT(h.analysis_file_id)
                    FILTER (WHERE h.has_halstead IS TRUE AND h.parse_ok IS TRUE),
                COUNT(g.analysis_file_id),
                COUNT(a.analysis_file_id),
                COUNT(d.analysis_file_id)
            FROM production p
            LEFT JOIN file_sonar_metrics s ON s.analysis_file_id = p.file_id
            LEFT JOIN file_ck_metrics c ON c.analysis_file_id = p.file_id
            LEFT JOIN file_halstead_metrics h ON h.analysis_file_id = p.file_id
            LEFT JOIN file_git_metrics g ON g.analysis_file_id = p.file_id
            LEFT JOIN file_architecture_metrics a ON a.analysis_file_id = p.file_id
            LEFT JOIN detailed_file_insights d ON d.analysis_file_id = p.file_id
        """, (analysis_id,))
        (
            production_total,
            sonar_rows,
            ck_rows,
            ck_applicable,
            halstead_rows,
            halstead_valid,
            git_rows,
            architecture_rows,
            adjusted_effort_rows,
        ) = cur.fetchone()

        # 3. Repository-wide debt and remediation aggregates.
        cur.execute("""
            SELECT
                COALESCE(SUM(s.total_principal), 0),
                COALESCE(SUM(s.ncloc), 0),
                SUM(d.base_remediation_minutes),
                SUM(d.adjusted_remediation_minutes),
                COUNT(d.analysis_file_id)
                    FILTER (WHERE d.adjusted_remediation_minutes IS NOT NULL)
            FROM analysis_files f
            LEFT JOIN file_sonar_metrics s ON s.analysis_file_id = f.file_id
            LEFT JOIN detailed_file_insights d ON d.analysis_file_id = f.file_id
            WHERE f.analysis_id = %s
        """, (analysis_id,))
        td_minutes, project_ncloc, base_minutes, adjusted_minutes, adjusted_count = cur.fetchone()

        cur.execute("""
            SELECT project_debt_ratio
            FROM analysis_summaries
            WHERE analysis_id = %s
        """, (analysis_id,))
        summary_row = cur.fetchone()
        debt_ratio = summary_row[0] if summary_row else None

        # 4. Risk/review-priority evidence.
        cur.execute("""
            SELECT
                COUNT(*),
                COALESCE(jsonb_object_agg(priority_level, priority_count)
                    FILTER (WHERE priority_level IS NOT NULL), '{}'::jsonb),
                COALESCE(jsonb_object_agg(evidence_status, evidence_count)
                    FILTER (WHERE evidence_status IS NOT NULL), '{}'::jsonb),
                COALESCE(jsonb_object_agg(model_status, model_count)
                    FILTER (WHERE model_status IS NOT NULL), '{}'::jsonb)
            FROM (
                SELECT
                    priority_level,
                    evidence_status,
                    model_status,
                    COUNT(*) OVER (PARTITION BY priority_level) AS priority_count,
                    COUNT(*) OVER (PARTITION BY evidence_status) AS evidence_count,
                    COUNT(*) OVER (PARTITION BY model_status) AS model_count
                FROM analysis_file_risk
                WHERE analysis_id = %s
            ) risk
        """, (analysis_id,))
        risk_count, priority_counts, evidence_counts, model_counts = cur.fetchone()

        # 5. SATD evidence.
        cur.execute("""
            SELECT
                COUNT(*),
                COALESCE(
                    (SELECT jsonb_object_agg(satd_type, type_count)
                     FROM (
                         SELECT satd_type, COUNT(*) AS type_count
                         FROM satd_comments
                         WHERE analysis_id = %s
                         GROUP BY satd_type
                     ) grouped),
                    '{}'::jsonb
                ),
                AVG(confidence)
            FROM satd_comments
            WHERE analysis_id = %s
        """, (analysis_id, analysis_id))
        satd_count, satd_types, avg_confidence = cur.fetchone()


        cur.execute("""
            SELECT status::text
            FROM analysis_stages
            WHERE analysis_id = %s
              AND stage = 'SATD_DETECTION'::enum_analysis_stages
              AND attempt_number = 1
        """, (analysis_id,))
        satd_stage = cur.fetchone()
        satd_stage_status = satd_stage[0] if satd_stage else "UNKNOWN"

        # 6. Dependency graph and architecture evidence.
        cur.execute("""
            SELECT
                COUNT(*),
                COUNT(DISTINCT f.file_id)
                    FILTER (WHERE d.is_cyclic_cc IS TRUE)
            FROM file_dependencies d
            JOIN analysis_files f
              ON f.file_id = d.from_file_id
            WHERE d.analysis_id = %s
        """, (analysis_id,))
        dependency_edges, files_in_cycles = cur.fetchone()

        cur.execute("""
            SELECT
                COUNT(*) FILTER (WHERE adjusted_remediation_minutes IS NOT NULL),
                SUM(base_remediation_minutes),
                SUM(adjusted_remediation_minutes)
            FROM detailed_file_insights
            WHERE analysis_id = %s
        """, (analysis_id,))
        architecture_count, architecture_base, architecture_adjusted = cur.fetchone()

        cur.execute("""
            SELECT status::text
            FROM analysis_stages
            WHERE analysis_id = %s
              AND stage = 'ARCHITECTURE_ANALYSIS'::enum_analysis_stages
              AND attempt_number = 1
        """, (analysis_id,))
        architecture_stage = cur.fetchone()
        architecture_stage_status = (
            architecture_stage[0] if architecture_stage else "UNKNOWN"
        )

        # 7. Forecasts, retaining the original model and fallback metadata.
        cur.execute("""
            SELECT
                forecast_key,
                model_version,
                target,
                horizon_unit,
                horizon,
                forecast_status,
                unavailable_reason,
                result
            FROM repository_td_forecasts
            WHERE analysis_id = %s
            ORDER BY horizon_unit, horizon, forecast_key
        """, (analysis_id,))
        forecast_rows = cur.fetchall()

        forecasts = [
            {
                "forecastKey": row[0],
                "modelVersion": row[1],
                "target": row[2],
                "horizonUnit": row[3],
                "horizon": row[4],
                "status": row[5],
                "unavailableReason": row[6],
                "result": row[7],
            }
            for row in forecast_rows
        ]

        # 8. Assessment completeness.
        core_coverage_complete = (
            production_total > 0
            and sonar_rows == production_total
            and git_rows == production_total
        )

        optional_evidence_complete = (
            satd_stage_status == "COMPLETED"
            and architecture_stage_status == "COMPLETED"
            and bool(forecasts)
        )

        assessment_status = (
            "COMPLETE"
            if core_coverage_complete and optional_evidence_complete
            else "PARTIAL"
        )

        limitations = []

        if production_total == 0:
            limitations.append("No eligible production files were discovered.")

        if sonar_rows < production_total:
            limitations.append("Sonar metric coverage is incomplete.")

        if ck_applicable < production_total:
            limitations.append(
                "CK metrics are not applicable or unavailable for some production files."
            )

        if halstead_valid < production_total:
            limitations.append("Valid Halstead metrics are unavailable for some production files.")

        if git_rows < production_total:
            limitations.append("Git metric coverage is incomplete.")

        if satd_stage_status != "COMPLETED":
            limitations.append(f"SATD detection stage status: {satd_stage_status}.")

        if architecture_stage_status != "COMPLETED":
            limitations.append(
                f"Architecture analysis stage status: {architecture_stage_status}."
            )

        if not forecasts:
            limitations.append("No repository TD forecasts were persisted.")

        if not risk_count:
            limitations.append("No file review-priority results were persisted.")

        if model_counts.get("NOT_RUN", 0):
            limitations.append(
                "AI risk inference was not run; review priority is heuristic only."
            )

        result = {
            "schemaVersion": "trace.final-assessment.v1",
            "status": assessment_status,
            "identity": {
                "analysisId": analysis_id,
                "repository": trigger.get("repository"),
                "branch": trigger.get("branch"),
                "commitSha": trigger.get("commitSha"),
            },
            "scope": {
                "discoveredFiles": discovered,
                "eligibleProductionFiles": production,
                "excludedFiles": {
                    "tests": tests,
                    "examples": examples,
                    "other": other,
                },
                "languages": languages,
            },
            "coverage": {
                "sonar": {"covered": sonar_rows, "total": production_total},
                "ck": {
                    "rows": ck_rows,
                    "applicable": ck_applicable,
                    "total": production_total,
                },
                "halstead": {
                    "rows": halstead_rows,
                    "valid": halstead_valid,
                    "total": production_total,
                },
                "git": {"covered": git_rows, "total": production_total},
                "riskPriority": {"covered": risk_count, "total": discovered},
                "architecture": {
                    "metrics": architecture_rows,
                    "adjustedRemediation": adjusted_effort_rows,
                    "total": production_total,
                },
            },
            "technicalDebt": {
                "totalTdMinutes": td_minutes,
                "projectNcloc": project_ncloc,
                "projectDebtRatio": debt_ratio,
                "baseRemediationMinutes": base_minutes,
                "adjustedRemediationMinutes": adjusted_minutes,
                "filesWithAdjustedRemediation": adjusted_count,
            },
            "riskAndPriority": {
                "priorityCounts": priority_counts,
                "evidenceStatusCounts": evidence_counts,
                "modelStatusCounts": model_counts,
                "interpretation": "HEURISTIC_REVIEW_PRIORITY",
            },
            "satd": {
                "stageStatus": satd_stage_status,
                "totalComments": satd_count,
                "typeCounts": satd_types,
                "averageConfidence": (
                    float(avg_confidence) if avg_confidence is not None else None
                ),
            },
            "architecture": {
                "stageStatus": architecture_stage_status,
                "dependencyEdges": dependency_edges,
                "filesInCycles": files_in_cycles,
                "filesWithAdjustedRemediation": architecture_count,
                "baseRemediationMinutes": architecture_base,
                "adjustedRemediationMinutes": architecture_adjusted,
            },
            "forecast": {
                "status": (
                    "UNAVAILABLE" if not forecasts
                    else "AVAILABLE" if all(
                        f["status"] == "AVAILABLE" for f in forecasts
                    )
                    else "PARTIAL"
                ),
                "count": len(forecasts),
                "forecasts": forecasts,
            },
            "limitations": limitations,
            "generatedAt": datetime.now(timezone.utc).isoformat(),
        }

        # psycopg returns Decimal values for numeric columns.
        # Convert them before JSON serialization.
        def normalize(value):
            if isinstance(value, dict):
                return {key: normalize(item) for key, item in value.items()}
            if isinstance(value, list):
                return [normalize(item) for item in value]
            if hasattr(value, "isoformat"):
                return value.isoformat()
            if hasattr(value, "as_tuple"):
                return float(value)
            return value

        result = normalize(result)
        serialized = json.dumps(result, allow_nan=False)

        cur.execute("""
            INSERT INTO analysis_final_assessments (
                analysis_id,
                schema_version,
                assessment_status,
                result
            )
            VALUES (%s, %s, %s, %s::jsonb)
            ON CONFLICT (analysis_id) DO UPDATE SET
                schema_version = EXCLUDED.schema_version,
                assessment_status = EXCLUDED.assessment_status,
                result = EXCLUDED.result,
                updated_at = now()
        """, (
            analysis_id,
            "trace.final-assessment.v1",
            assessment_status,
            serialized,
        ))

    return result
