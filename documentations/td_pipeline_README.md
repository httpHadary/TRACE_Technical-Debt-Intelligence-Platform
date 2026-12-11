# td_tools – TD data collection pipeline

Rebuilds the dataset of Tsoukalas et al. (2020), "Technical debt forecasting:
An empirical study on open-source repositories", at project, module and file
level (SonarQube + CKJM + Halstead + git history + Java Driller), and packs the
results into data marts for the forecasting work.

- Setup and running: [RUN_GUIDE.md](RUN_GUIDE.md); URL + branch, weekly: section 14
- Differences from the root pipeline: [PIPELINE_COMPARISON.md](PIPELINE_COMPARISON.md)
- SonarQube server: `docker/docker-compose.yml`

Quick start (run from this folder):
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python run_repos.py repos.csv --dry-run

Run on any GitHub repo (URL + branch, weekly snapshots; SonarQube running, `SONAR_TOKEN` exported).
Install once (works from any folder): `pip install -e .`

    from entry import run_analysis
    path = run_analysis("https://github.com/square/retrofit", "trunk")              # 150 weeks up to today
    path = run_analysis(url, "trunk", weeks=52, end="2019-12-31")                    # or since="2018-01-01"
    # -> .../mart_all_levels.csv  (read it with pandas; column "level" = project / module / file)

or `python run_from_url.py <url> --branch <branch> [--weeks 150] [--end DATE | --since DATE]` (exit codes
0 / 1 / 2 / 75, result in `result.json`). Details: RUN_GUIDE.md section 14.
Tests: `pytest -q test_entry.py test_run_from_url.py test_all_commits.py`.
`ckjm_ext.jar` is not in git: get it from the team and put it in this folder.
