"""Checks for run_from_url.py (no network, no SonarQube):   pytest test_run_from_url.py"""
import re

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
                   "--since", "2015-12-01", "--limit", "3"])
    out = capsys.readouterr().out
    assert code == 0 and "dry run" in out and "square_retrofit_trunk" in out
    assert "--pipeline-args=--limit 3 --since 2015-12-01" in out and "every commit" in out


@pytest.mark.parametrize("extra", [["--limit", "-1"], ["--since", "2015-13-45"], ["--since", "20151201"],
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
