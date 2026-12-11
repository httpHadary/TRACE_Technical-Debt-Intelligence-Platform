import pytest
import entry, run_from_url


def fake(code, res):
    def main(argv):
        print("log line"); print(__import__("json").dumps(res)); fake.argv = argv
        return code
    return main


def test_ok_returns_path(monkeypatch):
    monkeypatch.setattr(run_from_url, "main", fake(0, {"status": "OK", "mart_csv": "/m/x/mart_all_levels.csv"}))
    assert entry.run_analysis("https://github.com/a/b", "main", since="2020-01-01") == "/m/x/mart_all_levels.csv"
    assert fake.argv[:3] == ["https://github.com/a/b", "--branch", "main"] and "--since" in fake.argv


@pytest.mark.parametrize("code,exc", [(2, entry.InvalidInput), (75, entry.Busy), (1, entry.AnalysisFailed)])
def test_errors(monkeypatch, code, exc):
    monkeypatch.setattr(run_from_url, "main", fake(code, {"status": "X", "message": "m"}))
    with pytest.raises(exc):
        entry.run_analysis("u", "b")


def test_ok_without_csv_is_failure(monkeypatch):
    monkeypatch.setattr(run_from_url, "main", fake(0, {"status": "OK", "mart_csv": None}))
    with pytest.raises(entry.AnalysisFailed):
        entry.run_analysis("u", "b")
