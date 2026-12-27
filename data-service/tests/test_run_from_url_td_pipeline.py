"""Checks for run_from_url.py (no network, no SonarQube):   pytest test_run_from_url.py"""
import os
import re
import subprocess
from datetime import date

import pytest

import run_from_url as r


@pytest.mark.parametrize("url", [
    "https://github.com/square/retrofit", "https://github.com/square/retrofit.git",
    "https://github.com/square/retrofit/", "https://github.com/TooTallNate/Java-WebSocket.git",
    "https://github.com/a/b.github.io",
])
def test_good_urls(url):
    owner, repo = r.parse_url(url)
    assert owner and repo and not repo.endswith(".git")


@pytest.mark.parametrize("url", [
    "", None, "http://github.com/a/b", "https://gitlab.com/a/b", "git@github.com:a/b.git",
    "https://github.com/a", "https://github.com/a/b/extra", "https://github.com/../b",
    "https://github.com/a/b; rm -rf ~", "https://github.com/a/b c", "https://github.com/a/$(id)",
    "https://github.com/a/b\nhttps://evil.com", "-oProxyCommand=x", "https://github.com/a/b|x",
])
def test_bad_urls(url):
    with pytest.raises(r.InputError):
        r.parse_url(url)


@pytest.mark.parametrize("b", ["main", "master", "trunk", "release/1.x", "v1.2.3", "feature_x", "a-b"])
def test_good_branches(b):
    assert r.check_branch(b) == b


@pytest.mark.parametrize("b", ["", None, "-x", "a b", "a;b", "../x", "a..b", "x/", "x.lock", "$(id)",
                               "a\nb", "a|b", "/abs", "a//b", "x" * 101, "end."])
def test_bad_branches(b):
    with pytest.raises(r.InputError):
        r.check_branch(b)


def test_ids_are_safe_and_distinct():
    n1, k1 = r.make_ids("square", "retrofit", "trunk")
    n2, k2 = r.make_ids("square", "retrofit", "master")
    assert n1 != n2 and k1 != k2
    assert (n1, k1) == r.make_ids("square", "retrofit", "trunk")
    for n, k in ((n1, k1), (n2, k2)):
        assert re.fullmatch(r"[a-z0-9._-]+", n) and re.fullmatch(r"[a-z0-9._-]+:[a-z0-9._-]+", k)


def test_branch_slug_collisions_are_avoided():
    assert r.make_ids("o", "r", "release/1.x") != r.make_ids("o", "r", "release-1.x")
    assert r.make_ids("o", "r", "Main") != r.make_ids("o", "r", "main")


def test_dry_run_runs_nothing(capsys):
    code = r.main(["https://github.com/square/retrofit", "--branch", "trunk", "--dry-run",
                   "--weeks", "8", "--end", "2016-01-31", "--limit", "3"])
    out = capsys.readouterr().out
    assert code == 0 and "dry run" in out and "square_retrofit_trunk" in out
    assert "--pipeline-args=--limit 3" in out and "weekly, 8 weeks ending 2016-01-31" in out


def test_dry_run_passes_pinned_origin_to_the_scanner(capsys):
    sha = "a" * 40
    assert r.main(["https://github.com/a/b", "--branch", "main", "--end", "2026-12-10",
                   "--origin-sha", sha, "--dry-run"]) == 0
    assert f"--pipeline-args=--origin-sha {sha}" in capsys.readouterr().out


def test_weekly_history_is_pinned_to_the_requested_git_revision(tmp_path):
    from td_pipeline import weekly_revision

    def git(*args, **kwargs):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True, **kwargs).strip()

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Forecast Test")
    git("config", "user.email", "forecast@example.test")
    revisions = []
    for day in (1, 10, 11):
        stamp = f"2026-12-{day:02d}T12:00:00Z"
        git("-c", "commit.gpgsign=false", "commit", "--allow-empty", "-qm", stamp, "--date", stamp,
            env={**os.environ, "GIT_COMMITTER_DATE": stamp})
        revisions.append(git("rev-parse", "HEAD"))

    assert weekly_revision(tmp_path, "main", date(2026, 12, 3), revisions[1], "2026-12-10") == revisions[0]
    assert weekly_revision(tmp_path, "main", date(2026, 12, 10), revisions[1], "2026-12-10") == revisions[1]
    assert weekly_revision(tmp_path, "main", date(2026, 12, 12), revisions[1], "2026-12-19") == revisions[1]
    assert weekly_revision(tmp_path, "main", date(2026, 12, 12)) == revisions[2]


@pytest.mark.parametrize("extra", [["--limit", "-1"], ["--end", "2015-13-45"], ["--since", "2015-13-45"], ["--since", "20151201"], ["--end", "20151201"], ["--weeks", "-1"],
                                   ["--min-built-share", "2"], ["--force", "--update"]])
def test_bad_options(extra, capsys):
    assert r.main(["https://github.com/a/b", "--branch", "main", "--dry-run", *extra]) == 2
    assert "BAD_INPUT" in capsys.readouterr().out


def test_bad_url_or_branch_exit_code():
    assert r.main(["https://evil.com/a/b", "--branch", "main", "--dry-run"]) == 2
    assert r.main(["https://github.com/a/b", "--branch", "main; ls", "--dry-run"]) == 2


def test_busy_detection_and_no_stale_results(tmp_path):
    import fcntl
    assert r.is_busy(str(tmp_path)) is False
    with open(tmp_path / ".run_repos.lock", "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert r.is_busy(str(tmp_path)) is True
    assert r.is_busy(str(tmp_path)) is False
    (tmp_path / "x.zip").write_text("z")
    bad = r.build_result("x", "u", "b", str(tmp_path), str(tmp_path), {"status": "PIPELINE_FAILED"})
    assert bad["mart_zip"] is None and bad["tables"] == {}
    good = r.build_result("x", "u", "b", str(tmp_path), str(tmp_path), {"status": "OK"})
    assert good["mart_zip"].endswith("x.zip")


def _repo(tmp_path):
    import os, subprocess
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    def g(*a, when=None):
        e = dict(env, **({"GIT_COMMITTER_DATE": when, "GIT_AUTHOR_DATE": when} if when else {}))
        subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True, env=e)
    g("init", "-q", "-b", "main")
    g("commit", "-q", "--allow-empty", "-m", "a", when="2020-01-01T12:00:00+0000")
    g("commit", "-q", "--allow-empty", "-m", "b", when="2020-03-01T12:00:00+0000")
    g("update-ref", "refs/remotes/origin/main", "HEAD")
    return str(tmp_path)


def test_plan_window_end_and_defaults(tmp_path):
    import datetime as dt
    c = _repo(tmp_path)
    D = dt.date
    assert r.plan_window(c, "main", 150, "2020-02-01") == (150, D(2020, 2, 1))           # explicit end is kept
    assert r.plan_window(c, "main", 150, None, today=D(2020, 2, 20)) == (150, D(2020, 2, 20))   # default end = today
    assert r.plan_window(c, "main", 150, None, today=D(2026, 1, 1)) == (150, D(2020, 3, 1))     # ...cut at the last commit
    assert r.plan_window(c, "main", 0, None) == (9, D(2020, 3, 1))                      # whole history: 60 days -> 9 weeks


def test_plan_window_since(tmp_path):
    import datetime as dt
    c = _repo(tmp_path)
    D = dt.date
    assert r.plan_window(c, "main", 4, "2020-12-01", since="2020-01-08") == (4, D(2020, 1, 29))  # end ignored, 4 weeks forward
    n, e = r.plan_window(c, "main", 150, None, since="2020-01-08")                     # cut at the last commit
    assert e == D(2020, 1, 8) + dt.timedelta(weeks=n - 1) and e <= D(2020, 3, 1) and n == 8
    assert r.plan_window(c, "main", 0, None, since="2020-01-08")[0] == 8
    with pytest.raises(r.InputError):
        r.plan_window(c, "main", 10, None, since="2021-01-01")                         # after the last commit


def test_plan_window_resume_and_update(tmp_path):
    import datetime as dt
    c = _repo(tmp_path)
    old = {"weeks": 5, "end": "2020-01-29"}
    assert r.plan_window(c, "main", 150, None, old) == (5, dt.date(2020, 1, 29))       # a started run keeps its grid
    w, e = r.plan_window(c, "main", 150, None, old, update=True)                       # update: whole weeks added
    assert w == 10 and e == dt.date(2020, 1, 29) + dt.timedelta(weeks=5) and e >= dt.date(2020, 3, 1)
