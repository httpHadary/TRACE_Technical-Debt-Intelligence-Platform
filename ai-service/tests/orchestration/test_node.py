"""Connected forecasting regression against an isolated PostgreSQL schema."""
import csv
import os
from pathlib import Path
from uuid import uuid4

import pytest


def test_file_persistence_forecasts_use_each_files_measured_debt(tmp_path, monkeypatch):
    dsn = os.getenv("TRACE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Set TRACE_TEST_POSTGRES_DSN to run the PostgreSQL integration test")
    psycopg = pytest.importorskip("psycopg")
    from psycopg import sql
    from app.orchestration.repositories import analysis_persistence as persistence
    from app.orchestration.orchestrator.nodes import calculate_td_forecast

    schema = f"trace_forecast_test_{uuid4().hex}"
    schema_identifier = sql.Identifier(schema)
    migrations = Path(__file__).resolve().parents[3] / "backend-service/src/main/resources/db/migration"

    def connect():
        return psycopg.connect(dsn, options=f"-c search_path={schema}")

    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema_identifier))

    try:
        with connect() as conn:
            for migration in sorted(migrations.glob("V[1-6]__*.sql")):
                conn.execute(migration.read_text())
            conn.execute("INSERT INTO users(github_id,github_username) VALUES (1,'fixture')")
            conn.execute("""INSERT INTO repositories
                (github_repository_id,owner_github_id,owner_github_username,owner_type,
                 repo_name,full_name,repo_url,clone_url)
                VALUES (2,1,'fixture','User','project','fixture/project','fixture','fixture')""")
            conn.execute("""INSERT INTO analyses(repository_id,requested_by,branch,commit_sha,commit_date,status)
                VALUES (1,1,'main',%s,'2026-12-01T12:00:00Z','COMPLETED'),
                       (1,1,'main',%s,'2026-12-08T12:00:00Z','QUEUED')""", ("a"*40, "b"*40))
            conn.execute("INSERT INTO analysis_stages(analysis_id,stage) VALUES (2,'TD_PREDICTION')")

        monkeypatch.setattr(persistence, "_connect", connect)
        monkeypatch.setenv("TD_FORECAST_REGISTRY", str(tmp_path / "registry"))
        monkeypatch.setenv("TD_CHRONOS_ADAPTER_FACTORY", "")

        def persist_mart(analysis_id, week, files):
            mart = tmp_path / f"mart-{analysis_id}.csv"
            with mart.open("w", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["level", "week", "path", "sonar_sqale_index",
                                 "sonar_reliability_remediation_effort", "sonar_security_remediation_effort"])
                for path, measures in files:
                    writer.writerow(["file", week, path, *measures])
            persistence.persist_td_mart(analysis_id, 1, str(mart), week)

        persist_mart(1, "2026-12-01", [("A.java", (5, 0, 0)), ("B.java", (15, 5, 0))])
        persist_mart(2, "2026-12-08", [("A.java", (8, 2, 0)), ("B.java", (80, 7, 3)),
                                      ("Clean.java", (0, 0, 0))])
        with connect() as conn:
            conn.execute("""INSERT INTO analysis_files(analysis_id,repository_id,path,file_name)
                VALUES (2,1,'Dependency.java','Dependency.java')""")
            conn.execute("""INSERT INTO td_forecasts(analysis_id,analysis_file_id,ai_model_version,predicted_td_minutes)
                SELECT 2,file_id,'legacy-chronos',99 FROM analysis_files
                WHERE analysis_id=2 AND path='A.java'""")
            conn.execute("""INSERT INTO repository_td_forecasts
                (analysis_id,repository_id,bundle_id,forecast_key,model_version,target,origin_revision,
                 origin_utc,origin_revision_index,horizon_unit,horizon,endpoint_revision_index,
                 origin_stock_minutes,predicted_td_minutes,predicted_change_minutes,forecast_status,result)
                VALUES (1,1,%s,%s,'persistence-v1','native_total_principal_minutes',%s,
                        '2026-12-01T12:00:00Z',0,'revision_step',3,3,25,25,0,'AVAILABLE','{}')""",
                ("a"*64, "b"*64, "a"*40))
            conn.execute((migrations / "V7__file_td_forecast_horizons.sql").read_text())
            conn.execute((migrations / "V8__chronos_project_observations.sql").read_text())
            conn.execute((migrations / "V9__analysis_project_td_history.sql").read_text())

        state = {"trigger": {"analysisId": 2, "repositoryId": 1, "repository": "fixture/project",
                             "branch": "main", "commitSha": "b"*40}}
        for _ in range(2):
            result = calculate_td_forecast(state)
            assert result["td_prediction"]["persistedForecasts"] == 6
            assert result["td_prediction"]["persistedFileForecasts"] == 24

        with connect() as conn:
            project = conn.execute("""SELECT predicted_td_minutes FROM repository_td_forecasts
                WHERE analysis_id=2""").fetchall()
            assert project == [(100,)] * 6
            rows = conn.execute("""SELECT f.path,t.horizon_unit,t.horizon,t.origin_stock_minutes,
                       t.predicted_td_minutes,t.predicted_change_minutes,t.forecast_status,t.unavailable_reason
                FROM td_forecasts t JOIN analysis_files f ON f.file_id=t.analysis_file_id
                WHERE t.analysis_id=2 AND t.ai_model_version='persistence-v1'""").fetchall()
            horizons = {("elapsed_day", h) for h in (30, 60, 90)} | {
                ("revision_step", h) for h in (3, 4, 12)}
            expected = {
                (path, unit, horizon, debt, debt, 0 if debt is not None else None,
                 "AVAILABLE" if debt is not None else "UNAVAILABLE",
                 None if debt is not None else "MISSING_FILE_TD_MEASUREMENT")
                for path, debt in (("A.java", 10), ("B.java", 90), ("Clean.java", 0),
                                   ("Dependency.java", None))
                for unit, horizon in horizons
            }
            assert len(rows) == 24 and set(rows) == expected
            assert conn.execute("SELECT COUNT(*) FROM td_forecasts WHERE ai_model_version='legacy-chronos'").fetchone() == (1,)
            backfilled = conn.execute("""SELECT f.path,t.predicted_td_minutes
                FROM td_forecasts t JOIN analysis_files f ON f.file_id=t.analysis_file_id
                WHERE t.analysis_id=1 ORDER BY f.path""").fetchall()
            assert backfilled == [("A.java", 5), ("B.java", 20)]
    finally:
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema_identifier))
