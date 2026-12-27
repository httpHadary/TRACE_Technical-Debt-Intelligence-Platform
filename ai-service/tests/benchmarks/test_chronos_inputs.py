import csv
import os
from datetime import date, timedelta

import pytest

from app.benchmarks import chronos_adapter
from app.benchmarks.chronos_inputs import (
    DEBT_COMPONENTS, FEATURES, ChronosInputUnavailable, build_request,
    read_project_observations, shadow_enabled, validate_request,
)
from app.benchmarks.router import CHRONOS_VARIANT, forecast_origin


def revision(index):
    return f"{index:040x}"


def mart_row(index):
    commit_date = date(2024, 1, 1) + timedelta(days=index * 7)
    return {
        "level": "project", "project_id": "java-websocket", "sha": revision(index),
        "commit_date": commit_date.isoformat(), "week": commit_date.isoformat(),
        **{key: 100 + index * 4 for key in DEBT_COMPONENTS},
        **{key: 10 + 2 * feature + index for feature, key in enumerate(FEATURES)},
    }


def write_mart(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=[*mart_row(1), "target_td_3w"])
        writer.writeheader()
        writer.writerows(rows)


def test_native_project_history_caps_window_and_excludes_future(tmp_path):
    path = tmp_path / "mart.csv"
    rows = [mart_row(i) for i in range(1, 102)]
    rows.append(dict(mart_row(92), sha=revision(91), week="2025-10-07", git_commits_30d=99999))
    # A file row carries neither project stock nor project-level activity.
    rows.append(dict(mart_row(100), level="file", git_commits_30d=99999))
    rows[90]["ck_Ca"] = ""
    rows[91]["git_commits_30d"] = 0
    rows[99]["target_td_3w"] = 999999
    write_mart(path, reversed(rows))

    observations = read_project_observations(path, rows[100]["week"], revision(100))
    request, missing = build_request(observations, "owner/Java-WebSocket", revision(100))
    assert request["history_shas"] == [revision(i) for i in range(11, 101)]
    assert request["past_values"][-1] == 1500
    assert request["past_covariates"]["git_commits_30d"][-9] == 0
    assert request["past_covariates"]["ck_Ca"][-10] is None
    assert missing["ck_Ca"] == 1
    with pytest.raises(ValueError, match="exact past-only"):
        validate_request(dict(request, target_td_3w=999999))


@pytest.mark.parametrize(("problem", "reason"), [
    ("short", "CHRONOS_INSUFFICIENT_HISTORY"),
    ("missing_targets", "CHRONOS_INCOMPLETE_TARGET_HISTORY"),
    ("missing_feature", "CHRONOS_FEATURE_UNAVAILABLE"),
    ("future_date", "CHRONOS_INVALID_OBSERVATION_HISTORY"),
    ("missing_origin", "CHRONOS_ORIGIN_NOT_MEASURED"),
])
def test_ineligible_observations_have_specific_reasons(tmp_path, problem, reason):
    path = tmp_path / "mart.csv"
    rows = [mart_row(i) for i in range(1, 13)]
    if problem == "short":
        rows.pop(0)
    if problem == "missing_targets":
        rows[0]["sonar_reliability_remediation_effort"] = ""
    if problem == "missing_feature":
        for row in rows:
            row["git_lines_churned_90d"] = ""
    if problem == "future_date":
        rows[0]["commit_date"] = "2026-01-01"
    if problem == "missing_origin":
        rows.pop()
    write_mart(path, rows)
    observations = read_project_observations(path, "2025-01-01", revision(12))
    with pytest.raises(ChronosInputUnavailable, match=reason):
        build_request(observations, "owner/Java-WebSocket", revision(12))


def test_shadow_scope_uses_full_repository_identity(monkeypatch):
    monkeypatch.delenv("TD_CHRONOS_SHADOW_REPOSITORY", raising=False)
    assert not shadow_enabled("owner/Java-WebSocket")
    monkeypatch.setenv("TD_CHRONOS_SHADOW_REPOSITORY", "Owner/Java-WebSocket")
    assert shadow_enabled("owner/java-websocket")
    assert not shadow_enabled("someone-else/Java-WebSocket")


def test_checkpoint_rejects_unregistered_files(tmp_path):
    (tmp_path / "config.json").write_text("{}")
    with pytest.raises(ValueError, match="Unexpected pinned checkpoint artifact: config.json"):
        chronos_adapter.load_cpu(str(tmp_path))


def test_real_pinned_cpu_adapter(tmp_path):
    checkpoint = os.getenv("TRACE_TEST_CHRONOS_CHECKPOINT")
    if not checkpoint:
        pytest.skip("Set TRACE_TEST_CHRONOS_CHECKPOINT for pinned CPU inference")
    path = tmp_path / "mart.csv"
    rows = [mart_row(i) for i in range(1, 25)]
    rows[0]["ck_Ce"] = ""
    write_mart(path, rows)
    observations = read_project_observations(path, "2025-01-01", revision(24))
    request, _ = build_request(observations, "owner/Java-WebSocket", revision(24))
    adapter = chronos_adapter.load_cpu(checkpoint)
    assert chronos_adapter.load_cpu(checkpoint) is adapter
    results = forecast_origin(request, (3, 4, 12), adapter, chronos_adapter.forecast)
    for step in (3, 4):
        result = results[step]
        assert result.status == "SUCCESS"
        assert result.method == CHRONOS_VARIANT
        assert 0 <= result.interval_lower <= result.prediction <= result.interval_upper
    assert results[12].method == "persistence"
