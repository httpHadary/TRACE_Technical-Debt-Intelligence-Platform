"""PostgreSQL persistence for analysis stages and their collected data."""

import csv
import os
import re
from pathlib import Path
from pathlib import PurePosixPath

import psycopg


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
                   finished_at = CASE WHEN %s IN ('COMPLETED','FAILED','SKIPPED') THEN now() ELSE finished_at END,
                   error_message = %s
               WHERE analysis_id = %s AND stage = %s::enum_analysis_stages AND attempt_number = 1""",
            (status, status, status, message, analysis_id, stage),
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
    return str(value).strip().lower() in {"1", "true", "yes"}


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
CK_FIELDS = {name: kind for name, kind in {
    "has_ck": "bool", "n_classes": "int", "wmc": "float", "dit": "float", "noc": "float",
    "cbo": "float", "rfc": "float", "lcom": "float", "lcom3": "float", "ca": "float",
    "ce": "float", "npm": "float", "loc": "float", "dam": "float", "moa": "float",
    "mfa": "float", "cam": "float", "ic": "float", "cbm": "float", "amc": "float",
    "max_cc": "float", "avg_cc": "float",
}.items()}
HALSTEAD_FIELDS = {name: ("bool" if name in {"has_halstead", "parse_ok"} else
                          "int" if name in {"n1", "n2", "big_n1", "big_n2", "vocabulary", "length",
                                            "fn_count", "fn_complexity_max", "fn_cx_dist_1", "fn_cx_dist_2",
                                            "fn_cx_dist_4", "fn_cx_dist_6", "fn_cx_dist_8",
                                            "fn_cx_dist_10", "fn_cx_dist_12"} else "float")
                    for name in ("has_halstead", "parse_ok", "n1", "n2", "big_n1", "big_n2", "vocabulary",
                                 "length", "volume", "difficulty", "effort", "fn_count", "fn_complexity_max",
                                 "fn_complexity_mean", "fn_cx_dist_1", "fn_cx_dist_2", "fn_cx_dist_4",
                                 "fn_cx_dist_6", "fn_cx_dist_8", "fn_cx_dist_10", "fn_cx_dist_12")}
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


def _insert_metrics(cur, table, file_id, row, fields, prefix=""):
    columns, values = ["analysis_file_id"], [file_id]
    for name, kind in fields.items():
        raw = row.get(prefix + name)
        value = _bool(raw) if kind == "bool" and raw != "" else _number(raw, kind)
        if value is not None or (kind == "bool" and raw != ""):
            columns.append(name)
            values.append(value)
    names = ",".join(columns)
    placeholders = ",".join(["%s"] * len(values))
    updates = ",".join(f"{column}=EXCLUDED.{column}" for column in columns[1:])
    cur.execute(f"INSERT INTO {table} ({names}) VALUES ({placeholders}) "
                f"ON CONFLICT (analysis_file_id) DO UPDATE SET {updates or 'analysis_file_id=EXCLUDED.analysis_file_id'}",
                values)


def persist_td_mart(analysis_id: int, repository_id: int, mart_path: str, through: str):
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
            _insert_metrics(cur, "file_sonar_metrics", file_id, row, SONAR_FIELDS, "sonar_")
            _insert_metrics(cur, "file_ck_metrics", file_id, row, CK_FIELDS, "ck_")
            _insert_metrics(cur, "file_halstead_metrics", file_id, row, HALSTEAD_FIELDS, "halstead_")
            _insert_metrics(cur, "file_git_metrics", file_id, row, GIT_FIELDS, "git_")
        cur.execute("""INSERT INTO analysis_summaries
             (analysis_id,total_files_analyzed,total_td_minutes,project_ncloc,calculated_at)
             SELECT %s, count(*), COALESCE(sum(s.total_principal),0), COALESCE(sum(s.ncloc),0), now()
             FROM analysis_files f LEFT JOIN file_sonar_metrics s ON s.analysis_file_id=f.file_id
             WHERE f.analysis_id=%s ON CONFLICT (analysis_id) DO UPDATE SET
             total_files_analyzed=EXCLUDED.total_files_analyzed,total_td_minutes=EXCLUDED.total_td_minutes,
             project_ncloc=EXCLUDED.project_ncloc,calculated_at=now()""", (analysis_id, analysis_id))
    return len(rows)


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


def analysis_completed(analysis_id: int):
    skipped = ("ARCHITECTURE_ANALYSIS", "TD_PREDICTION", "FINAL_ASSESSMENT")
    with _connect() as conn, conn.cursor() as cur:
        for stage in skipped:
            cur.execute("UPDATE analysis_stages SET status='SKIPPED',finished_at=now(),"
                        "error_message='Not part of the data-pipeline integration yet' "
                        "WHERE analysis_id=%s AND stage=%s::enum_analysis_stages AND status='PENDING'",
                        (analysis_id, stage))
        cur.execute("UPDATE analyses SET status='COMPLETED',current_stage=NULL,error_message=NULL,finished_at=now() "
                    "WHERE analysis_id=%s", (analysis_id,))
