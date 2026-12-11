"""Checks for the per-commit changes (no SonarQube, no build):   pytest test_all_commits.py"""
import datetime as dt
import os
import subprocess

import pandas as pd
import pytest

import td_pipeline as tp
import weeklabel as wl


def git(repo, *args, when=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    if when:
        env.update(GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=env, check=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    c = lambda m, when: git(tmp_path, "commit", "-q", "--allow-empty", "-m", m, when=when)
    c("c1", "2017-02-24T13:00:00+0000")
    c("c2", "2017-02-24T13:00:00+0000")            # same second as c1
    c("c3", "2017-02-24T12:00:00+0000")            # older than c2 (rebased history)
    git(tmp_path, "switch", "-q", "-c", "side")
    c("side1", "2017-02-25T10:00:00+0000")
    git(tmp_path, "switch", "-q", "main")
    git(tmp_path, "merge", "-q", "--no-ff", "side", "-m", "merge", when="2017-02-26T10:00:00+0000")
    c("c4", "2017-03-01T09:00:00+0000")
    return tmp_path


def test_commit_plan_is_every_first_parent_commit_in_order(repo):
    plan = tp.commit_plan(str(repo), "main")
    assert len(plan) == 5                                       # c1 c2 c3 merge c4 (side1 is inside the merge)
    msgs = [git(repo, "log", "-1", "--format=%s", sha).stdout.strip() for _, sha in plan]
    assert msgs == ["c1", "c2", "c3", "merge", "c4"]
    times = [dt.datetime.strptime(l, "%Y-%m-%d %H:%M:%S") for l, _ in plan]
    assert all((b - a).total_seconds() >= 60 for a, b in zip(times, times[1:]))   # strictly increasing
    assert len({l for l, _ in plan}) == 5                                          # unique labels


def test_commit_plan_since_and_limit_args(repo):
    assert len(tp.commit_plan(str(repo), "main", since="2017-02-26")) == 2


def test_analysis_date_weekly_unchanged_and_commit_exact():
    assert tp.analysis_date(dt.date(2017, 1, 27), 0) == "2017-01-27"
    assert tp.analysis_date("2017-01-27", 0) == "2017-01-27"
    assert tp.analysis_date("2017-02-24 13:05:22", 0) == "2017-02-24T13:05:22+0000"
    assert tp.analysis_date("2017-02-24 13:05:22", 2) == "2017-02-24T13:05:40+0000"
    assert tp.analysis_date("2017-02-24 13:05:22", 99) == "2017-02-24T13:06:16+0000"   # capped: < 60 s


def test_week_label_fmt_keeps_both_formats():
    s = pd.Series(["2017-01-27", "2017-02-24 13:05:22", "2017-02-24T13:05:22"])
    assert list(wl.fmt(s)) == ["2017-01-27", "2017-02-24 13:05:22", "2017-02-24 13:05:22"]
    assert list(wl.fmt(pd.Series(pd.to_datetime(["2017-01-27", "2017-02-03"])))) == ["2017-01-27", "2017-02-03"]
    assert list(wl.fmt(pd.Series(pd.to_datetime(["2017-01-27 00:00:00", "2017-01-27 05:00:00"])))) == \
        ["2017-01-27 00:00:00", "2017-01-27 05:00:00"]


def test_drop_partial_removes_unfinished_snapshot(tmp_path):
    a, b = "2017-02-24 13:00:00", "2017-02-24 13:01:00"
    (tmp_path / "raw_sonar_project.csv").write_text(f"week;sha;bugs\n{a};s1;1\n{b};s2;2\n")
    (tmp_path / "raw_sonar_file.csv").write_text(f"week;sha;path\n{a};s1;X.java\n{b};s2;X.java\n{b};s2;Y.java\n")
    (tmp_path / "raw_hist_file.csv").write_text(f"week;sha\n{b};s2\n")
    assert tp.drop_partial(str(tmp_path), {a}) == {b}
    assert (tmp_path / "raw_sonar_file.csv").read_text().replace("\r", "") == f"week;sha;path\n{a};s1;X.java\n"
    assert "s2" in (tmp_path / "raw_hist_file.csv").read_text()               # rebuilt later, left alone
    assert tp.drop_partial(str(tmp_path), {a}) == set()                       # nothing left to clean


def test_branch_and_flag_checks_exit(monkeypatch):
    for argv in (["--repo-url", "u", "--key", "k", "--work", "w", "--out", "o", "--token", "t", "--branch", "a;b"],
                 ["--repo-url", "u", "--key", "k", "--work", "w", "--out", "o", "--token", "t",
                  "--all-commits", "--plan-csv", "p.csv"],
                 ["--repo-url", "u", "--key", "k", "--work", "w", "--out", "o", "--token", "t", "--since", "2017-01-01"]):
        monkeypatch.setattr("sys.argv", ["td_pipeline.py", *argv])
        with pytest.raises(SystemExit) as e:
            tp.main()
        assert e.value.code not in (0, None)
