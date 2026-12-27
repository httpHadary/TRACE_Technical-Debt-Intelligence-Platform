"""Verify the opt-in Chronos overlay through collection, PostgreSQL and the API."""

import csv
import json
import os
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

import pytest


@pytest.mark.parametrize(("pinned_history", "use_checkpoint"), [
    pytest.param(False, False, id="legacy"),
    pytest.param(True, False, id="shared-history"),
    pytest.param(True, True, id="shared-history-cpu"),
])
def test_shadow_prediction_and_fallback_keep_served_persistence(tmp_path, monkeypatch, pinned_history, use_checkpoint):
    dsn = os.getenv("TRACE_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Set TRACE_TEST_POSTGRES_DSN for PostgreSQL integration")
    checkpoint = os.getenv("TRACE_TEST_CHRONOS_CHECKPOINT")
    if use_checkpoint and not checkpoint:
        pytest.skip("Set TRACE_TEST_CHRONOS_CHECKPOINT to test native CPU predictions through the API")
    psycopg = pytest.importorskip("psycopg")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from psycopg import sql

    from app.benchmarks import chronos_adapter
    from app.benchmarks.chronos_inputs import DEBT_COMPONENTS, FEATURES
    from app.orchestration.orchestrator import nodes
    from prediction.forecasting_mvp.api import register_fastapi_routes
    from prediction.forecasting_mvp.persistence_flow import load_presentation

    original_connect = psycopg.connect
    schema = f"trace_chronos_test_{uuid4().hex}"
    schema_name = sql.Identifier(schema)
    migrations = Path(__file__).resolve().parents[3] / "backend-service/src/main/resources/db/migration"
    with original_connect(dsn, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema_name))

    def connect(*args, **kwargs):
        return original_connect(dsn, options=f"-c search_path={schema}")

    try:
        origin = f"{12:040x}"
        start = date(2024, 1, 1)
        through = (start + timedelta(weeks=11)).isoformat()
        with connect() as conn:
            for migration in sorted(migrations.glob("V*__*.sql")):
                conn.execute(migration.read_text())
            conn.execute("INSERT INTO users(github_id,github_username) VALUES (1,'fixture')")
            conn.execute("""INSERT INTO repositories
                (github_repository_id,owner_github_id,owner_github_username,owner_type,
                 repo_name,full_name,repo_url,clone_url)
                VALUES (2,1,'owner','User','Java-WebSocket','owner/Java-WebSocket','fixture','fixture')""")
            analysis_id = conn.execute(
                """INSERT INTO analyses(repository_id,requested_by,branch,commit_sha,commit_date,status)
                   VALUES (1,1,'main',%s,%s,'QUEUED') RETURNING analysis_id""", (origin, through),
            ).fetchone()[0]
            conn.execute("""INSERT INTO analysis_stages (analysis_id,stage)
                VALUES (%s,'REPO_MINING'), (%s,'DATA_GATHERING'), (%s,'DATA_PREPROCESSING'), (%s,'TD_PREDICTION')""",
                (analysis_id, analysis_id, analysis_id, analysis_id))

        mart = tmp_path / "mart.csv"
        columns = ["level", "project_id", "path", "week", "sha", "commit_date", *DEBT_COMPONENTS, *FEATURES]
        project_rows = []
        for i in range(12):
            day = (start + timedelta(weeks=i)).isoformat()
            project_rows.append({
                "level": "project", "project_id": "Java-WebSocket", "week": day,
                "commit_date": day, "sha": f"{i + 1:040x}",
                **{field: 100 + i for field in DEBT_COMPONENTS},
                **{field: i for field in FEATURES},
            })
        with mart.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            if pinned_history:
                writer.writerows({**row, DEBT_COMPONENTS[0]: 999, "git_commits_30d": 99} for row in project_rows)
            else:
                writer.writerows(project_rows)
            writer.writerow({
                "level": "file", "path": "File.java", "week": through,
                **dict(zip(DEBT_COMPONENTS, (10, 20, 30), strict=True)),
            })
        monkeypatch.setattr(psycopg, "connect", connect)
        monkeypatch.setenv("DB_PASSWORD", "fixture")
        monkeypatch.setenv("TD_FORECAST_REGISTRY", str(tmp_path / "registry"))
        monkeypatch.setenv("TD_CHRONOS_SHADOW_REPOSITORY", "owner/Java-WebSocket")
        monkeypatch.delenv("TD_CHRONOS_ADAPTER_FACTORY", raising=False)
        handoff = {"status": "COMPLETED", "csvPath": str(mart), "through": through}
        project_mart = tmp_path / "mart_project.csv"
        if pinned_history:
            handoff["originSha"] = origin
            with project_mart.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=columns)
                writer.writeheader()
                writer.writerow({**project_rows[0], "week": (start - timedelta(weeks=1)).isoformat(),
                                 DEBT_COMPONENTS[0]: None, "git_commits_30d": 99})
                writer.writerows(project_rows)
            manifest_path = tmp_path / "manifest.json"
            manifest_path.write_text(json.dumps({"analyzer_per_run": {"Java-WebSocket": [{
                "sonarqube_version": "26.8", "quality_profile": "Sonar way", "rules_hash": "1" * 16,
            }]}}))
        monkeypatch.setattr(nodes, "_data_service_post", lambda *_: handoff)
        native = chronos_adapter.load_cpu(checkpoint) if use_checkpoint else None

        class Adapter:
            model_id = native.model_id if native else "fixture-model"
            model_revision = native.model_revision if native else "fixture-revision"
            crossing = False
            calls = 0
            request = None

            def predict(self, request, variant):
                self.calls += 1
                self.request = request
                assert request["origin_sha"] == origin
                assert request["past_values"] == [3 * (100 + i) for i in range(12)]
                assert request["past_covariates"]["git_commits_30d"] == list(range(12))
                if self.crossing:
                    return [[440., 430., 450.]] * 12
                if native:
                    return native.predict(request, variant)
                return [[400., 430., 450.]] * 12

        adapter = Adapter()
        monkeypatch.setattr(chronos_adapter, "load_cpu", lambda _: adapter)
        state = {"trigger": {
            "analysisId": analysis_id, "repositoryId": 1, "repository": "owner/Java-WebSocket",
            "branch": "main", "commitSha": origin,
        }}
        nodes.collect_td_mart(state)
        if pinned_history:
            # Forecasting starts after the data-service artifacts are no longer accessible.
            project_mart.rename(tmp_path / "project.saved")
            mart.rename(tmp_path / "combined.saved")
        analysis = nodes.calculate_td_forecast(state)["td_prediction"]
        assert analysis["persistedForecasts"] == 6
        assert analysis["model"] == "persistence"
        assert adapter.calls == 1
        with connect() as conn:
            source = conn.execute("SELECT observations, available_at FROM analysis_chronos_inputs").fetchone()
            assert len(source[0]) == 12 and source[0][-1]["revision"] == origin
        served_minutes = 333 if pinned_history else 60
        if pinned_history:
            bundle = load_presentation(tmp_path / "registry" / analysis["bundleId"])
            assert adapter.request["history_shas"] == [row["revision"] for row in bundle["history"]]
            assert adapter.request["past_values"] == [row["stock_minutes"] for row in bundle["history"]]
            (tmp_path / "project.saved").rename(project_mart)
            (tmp_path / "combined.saved").rename(mart)

        app = FastAPI()
        register_fastapi_routes(app)
        with TestClient(app) as client:
            url = analysis["forecastsPath"]

            def get(horizon, unit="revision_step"):
                response = client.get(url, params={"horizon": horizon, "horizon_unit": unit, "model": "persistence"})
                assert response.status_code == 200, response.text
                return response.json()[0]

            for step in (3, 4):
                row = get(step)
                shadow = row["shadow_forecast"]
                assert row["prediction_minutes"] == served_minutes and row["model_version"] == "persistence-v1"
                assert shadow["selected_model"] == shadow["actual_model"] == "chronos_quality_activity"
                assert shadow["status"] == "SUCCESS"
                assert shadow["horizon_revision_steps"] == step
                assert 0 <= shadow["interval_lower"] <= shadow["prediction_minutes"] <= shadow["interval_upper"]
                if not native:
                    assert shadow["prediction_minutes"] == 430
                assert shadow["selected_model_revision"] == adapter.model_revision
                assert shadow["interval_status"] == "UNCALIBRATED"
                assert shadow["persistence_reference_minutes"] == 333
                assert shadow["available_at"] == source[1].isoformat()
            for horizon, unit in ((12, "revision_step"), (30, "elapsed_day"), (60, "elapsed_day"), (90, "elapsed_day")):
                assert "shadow_forecast" not in get(horizon, unit)

            adapter.crossing = True
            nodes.collect_td_mart(state)
            nodes.calculate_td_forecast(state)
            assert adapter.calls == 2
            fallback = get(3)["shadow_forecast"]
            assert fallback["available_at"] == source[1].isoformat()
            assert fallback["selected_model"] == "chronos_quality_activity"
            assert fallback["actual_model"] == "persistence"
            assert fallback["fallback_reason"] == "CHRONOS_QUANTILE_CROSSING"
            assert fallback["prediction_minutes"] == 333 and fallback["interval_lower"] is None
            assert get(3)["prediction_minutes"] == served_minutes

            if pinned_history:
                with connect() as conn:
                    conn.execute("""UPDATE analysis_chronos_inputs SET
                        observations=jsonb_set(observations, '{0,minutes}', '999')""")
                nodes.calculate_td_forecast(state)
                row = get(3)
                assert row["prediction_minutes"] == served_minutes
                assert row["shadow_forecast"]["status"] == "SKIPPED"
                assert row["shadow_forecast"]["fallback_reason"] == "CHRONOS_PROJECT_HISTORY_MISMATCH"
                assert adapter.calls == 2

            with connect() as conn:
                conn.execute("UPDATE analysis_chronos_inputs SET observations='[]'::jsonb")
            nodes.calculate_td_forecast(state)
            skipped = get(3)["shadow_forecast"]
            assert skipped["status"] == "SKIPPED" and skipped["fallback_reason"] == "CHRONOS_ORIGIN_NOT_MEASURED"
            assert adapter.calls == 2

            if pinned_history:
                manifest_path.unlink()
                nodes.collect_td_mart(state)
                unavailable = nodes.calculate_td_forecast(state)["td_prediction"]
                url = unavailable["forecastsPath"]
                row = get(3)
                assert row["prediction_minutes"] is None
                assert row["shadow_forecast"]["status"] == "SKIPPED"
                assert adapter.calls == 2
    finally:
        with original_connect(dsn, autocommit=True) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema_name))
