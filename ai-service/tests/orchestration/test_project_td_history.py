"""Exercise pinned collection and forecast history against PostgreSQL."""
import csv
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest

from app.orchestration.repositories.project_td_history import COMPONENT_COLUMNS, pinned_project_history

ORIGIN = "d" * 40
FIRST = "a" * 40
SECOND = "b" * 40
FOREIGN = "c" * 40
THROUGH = "2026-12-01"


def fixture_mart(tmp_path, origin_minutes=72, include_origin=True):
    path = tmp_path / "mart_all_levels.csv"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=[
            "level", "project_id", "week", "sha", "path", *COMPONENT_COLUMNS,
        ])
        writer.writeheader()
        rows = [(FIRST, "2026-11-03", (20, 0, 0)), (FIRST, "2026-11-10", (20, 0, 0)),
                (SECOND, "2026-11-17", (30, 0, 4)), (FOREIGN, "2026-12-08", (800, 0, 0))]
        if include_origin:
            rows.append((ORIGIN, THROUGH, (origin_minutes, 0, 4)))
        else:
            rows.append((FOREIGN, THROUGH, (900, 0, 0)))
        for sha, week, values in rows:
            writer.writerow(dict(level="project", project_id="repo", week=week, sha=sha,
                                 **dict(zip(COMPONENT_COLUMNS, values, strict=True))))
        writer.writerow(dict(level="file", path="A.java", week=THROUGH,
                             **dict(zip(COMPONENT_COLUMNS, (5, 0, 0), strict=True))))

    profile = {"sonarqube_version": "26.8", "quality_profile": "Sonar way", "rules_hash": "1" * 16}
    (tmp_path / "manifest.json").write_text(json.dumps({"analyzer_per_run": {"repo": [profile, profile]}}))
    return path


def test_pinned_series_rejects_mixed_analyzer_profiles(tmp_path):
    mart = fixture_mart(tmp_path)
    manifest = tmp_path / "manifest.json"
    value = json.loads(manifest.read_text())
    value["analyzer_per_run"]["repo"][1]["rules_hash"] = "2" * 16
    manifest.write_text(json.dumps(value))
    rows, domain = pinned_project_history(mart, THROUGH, ORIGIN)
    assert domain == "td-mart-unverified"
    assert [(row.revision, row.components) for row in rows] == [(ORIGIN, (None, None, None))]


def test_pinned_series_ignores_repeats_and_foreign_origin(tmp_path):
    path = fixture_mart(tmp_path, include_origin=False)
    rows, _ = pinned_project_history(path, THROUGH, ORIGIN)
    assert [(row.revision, row.components) for row in rows] == [
        (FIRST, (20, 0, 0)), (SECOND, (30, 0, 4)), (ORIGIN, (None, None, None)),
    ]


def test_single_analysis_forecasts_from_persisted_weekly_history(tmp_path, monkeypatch):
    dsn = os.getenv("TRACE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Set TRACE_TEST_POSTGRES_DSN for PostgreSQL integration")
    psycopg = pytest.importorskip("psycopg")
    from psycopg import sql
    from app.orchestration.orchestrator import nodes
    from app.orchestration.repositories import analysis_persistence as persistence
    from prediction.forecasting_mvp.persistence_flow import load_presentation

    schema = f"trace_weekly_history_{uuid4().hex}"
    schema_name = sql.Identifier(schema)

    def connect():
        return psycopg.connect(dsn, options=f"-c search_path={schema}")

    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema_name))
    try:
        migrations = Path(__file__).resolve().parents[3] / "backend-service/src/main/resources/db/migration"
        with connect() as conn:
            for migration in sorted(migrations.glob("V*__*.sql")):
                conn.execute(migration.read_text())
            conn.execute("INSERT INTO users(github_id,github_username) VALUES (1,'fixture')")
            conn.execute("""INSERT INTO repositories
                (github_repository_id,owner_github_id,owner_github_username,owner_type,
                 repo_name,full_name,repo_url,clone_url)
                VALUES (2,1,'fixture','User','repo','fixture/repo','fixture','fixture')""")
            analysis_id = conn.execute(
                """INSERT INTO analyses(repository_id,requested_by,branch,commit_sha,commit_date)
                   VALUES (1,1,'main',%s,'2026-12-01T14:30:00Z') RETURNING analysis_id""", (ORIGIN,),
            ).fetchone()[0]
            conn.execute("""INSERT INTO analysis_stages (analysis_id,stage)
                SELECT %s, unnest(ARRAY['REPO_MINING','DATA_GATHERING','DATA_PREPROCESSING','TD_PREDICTION']::enum_analysis_stages[])
                """, (analysis_id,))
        mart = fixture_mart(tmp_path)
        monkeypatch.setattr(persistence, "_connect", connect)
        monkeypatch.setenv("TD_FORECAST_REGISTRY", str(tmp_path / "registry"))
        monkeypatch.delenv("TD_CHRONOS_SHADOW_REPOSITORY", raising=False)
        monkeypatch.setattr(nodes, "_data_service_post", lambda *_: {
            "status": "COMPLETED", "csvPath": str(mart), "through": THROUGH, "originSha": ORIGIN,
        })
        state = {"trigger": {"analysisId": analysis_id, "repositoryId": 1,
                             "branch": "main", "repository": "fixture/repo", "commitSha": ORIGIN}}
        nodes.collect_td_mart(state)
        result = nodes.calculate_td_forecast(state)
        bundle = load_presentation(tmp_path / "registry" / result["td_prediction"]["bundleId"])
        assert [r["revision"] for r in bundle["history"]] == [FIRST, SECOND, ORIGIN]
        assert [r["stock_minutes"] for r in bundle["history"]] == [20, 34, 76]
        assert {row["origin_utc"] for row in bundle["forecasts"]} == {"2026-12-01T14:30:00Z"}
        assert {row["origin_revision_index"] for row in bundle["forecasts"]} == {2}
        assert persistence.load_project_td_history(analysis_id, 1, "unrelated") == []

        # A retry with matching origin and new evidence replaces stale forecasts.
        fixture_mart(tmp_path, origin_minutes=84)
        nodes.collect_td_mart(state)
        nodes.calculate_td_forecast(state)
        with connect() as conn:
            assert conn.execute("SELECT predicted_td_minutes FROM repository_td_forecasts").fetchall() == [(88,)] * 6
            assert conn.execute("SELECT count(*) FROM analysis_project_td_history").fetchone() == (3,)

        fixture_mart(tmp_path, include_origin=False)
        nodes.collect_td_mart(state)
        nodes.calculate_td_forecast(state)
        with connect() as conn:
            assert conn.execute("""SELECT origin_revision, predicted_td_minutes, forecast_status
                FROM repository_td_forecasts""").fetchall() == [(ORIGIN, None, "UNAVAILABLE")] * 6
    finally:
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema_name))
