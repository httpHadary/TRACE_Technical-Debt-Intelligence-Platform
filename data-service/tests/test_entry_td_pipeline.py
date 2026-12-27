import pytest
import entry, run_from_url


def fake(code, res):
    def main(argv):
        print("log line"); print(__import__("json").dumps(res)); fake.argv = argv
        return code
    return main


def test_ok_returns_path(monkeypatch):
    monkeypatch.setattr(run_from_url, "main", fake(0, {"status": "OK", "mart_csv": "/m/x/mart_all_levels.csv"}))
    origin = "a" * 40
    assert entry.run_analysis("https://github.com/a/b", "main", weeks=52, end="2020-01-01",
                              origin_sha=origin) == "/m/x/mart_all_levels.csv"
    assert fake.argv[:3] == ["https://github.com/a/b", "--branch", "main"] and "--weeks" in fake.argv and "--end" in fake.argv
    assert fake.argv[fake.argv.index("--origin-sha") + 1] == origin


@pytest.mark.parametrize("code,exc", [(2, entry.InvalidInput), (75, entry.Busy), (1, entry.AnalysisFailed)])
def test_errors(monkeypatch, code, exc):
    monkeypatch.setattr(run_from_url, "main", fake(code, {"status": "X", "message": "m"}))
    with pytest.raises(exc):
        entry.run_analysis("u", "b")


def test_ok_without_csv_is_failure(monkeypatch):
    monkeypatch.setattr(run_from_url, "main", fake(0, {"status": "OK", "mart_csv": None}))
    with pytest.raises(entry.AnalysisFailed):
        entry.run_analysis("u", "b")


def test_defaults_and_since_wins(monkeypatch):
    monkeypatch.setattr(run_from_url, "main", fake(0, {"status": "OK", "mart_csv": "/p.csv"}))
    entry.run_analysis("https://github.com/a/b", "main")
    assert fake.argv[3:5] == ["--weeks", "150"] and "--end" not in fake.argv and "--since" not in fake.argv
    entry.run_analysis("https://github.com/a/b", "main", 20, "2020-02-01", "2019-01-07")   # weeks, end, since
    assert "--since" in fake.argv and "--end" not in fake.argv and fake.argv[4] == "20"


def test_pyproject_lists_every_module():
    import glob, os, re
    here = os.path.dirname(os.path.abspath(entry.__file__))
    listed = set(re.findall(r'"(\w+)"', open(os.path.join(here, "pyproject.toml")).read().split("py-modules")[1].split("]")[0]))
    real = {os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(here, "*.py"))
            if not os.path.basename(f).startswith("test_")}
    assert listed == real
