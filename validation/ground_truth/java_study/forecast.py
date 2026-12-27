"""Historical Java-only principal in Sonar analysis time, using real future measurements."""

import argparse
import math
import resource
import sqlite3
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from ..harness import digest, file_digest, write
from ..predictive import verify_assets

DATABASE = "8eb329e5e5690b884b98df824c4b94fc7582c5d610fa3bd12784b1e417b2684e"
HORIZONS = (1, 10, 30)
SQL = """
SELECT m.project_id, a.date, a.revision, m.analysis_key, m.quality_profiles, m.sqale_index,
       m.reliability_remediation_effort, m.security_remediation_effort,
       m.sqale_index + m.reliability_remediation_effort + m.security_remediation_effort
FROM sonar_measures m JOIN sonar_analysis a USING(project_id, analysis_key)
JOIN git_commits g ON g.project_id=a.project_id AND g.commit_hash=a.revision
WHERE g.in_main_branch='True' AND substr(g.committer_date,1,19)=a.date
  AND m.ncloc>0 AND m.ncloc_language_distribution='java='||m.ncloc
  AND instr(m.quality_profiles,'"language":"java"')>0
  AND length(m.quality_profiles)-length(replace(m.quality_profiles,'"language"',''))=10
ORDER BY m.project_id, a.date
"""


def series(path):
    if file_digest(path) != DATABASE:
        raise ValueError("Unexpected Technical Debt Dataset v2.0.1")
    projects = defaultdict(list)
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        for project, stamp, revision, key, profile, maintain, reliability, security, total in db.execute(SQL):
            parts = [maintain, reliability, security]
            if any(type(x) is not int or x < 0 for x in parts) or sum(parts) != total:
                raise ValueError(key)
            projects[project].append((stamp, revision, key, profile, parts, total))
    for name, rows in projects.items():
        if len(set(r[3] for r in rows)) != 1 or any(len({r[k] for r in rows}) != len(rows) for k in range(3)):
            raise ValueError(name)
    return projects


def windows(projects):
    # Each context and its future are disjoint from the next window.
    for project, rows in sorted(projects.items()):
        for start in range(0, len(rows) - 119, 120):
            yield project, rows[start : start + 90], rows[start + 90 : start + 120]


def baseline(values, horizon):
    last = values[-1]
    slope = (last - values[0]) / (len(values) - 1)
    return dict(persistence=last, drift=max(0, last + horizon * slope), recent_mean=mean(values[-10:]))


def measure(rows):
    result = dict(n=len(rows), changed=sum(r["actual"] != r["points"]["persistence"] for r in rows))
    for arm in rows[0]["points"]:
        errors = [r["points"][arm] - r["actual"] for r in rows]
        result[arm] = dict(
            mae=mean(map(abs, errors)), rmse=math.sqrt(mean(e * e for e in errors)), bias=mean(errors)
        )
    return result


def run(db, checkpoint):
    import numpy as np
    from prediction.forecasting_mvp.chronos_adapter import ChronosSmallAdapter

    start = time.perf_counter()
    projects = series(db)
    panel = list(windows(projects))
    model = verify_assets(checkpoint, "chronos-small")
    with TemporaryDirectory() as tmp:
        for name in model["artifacts"]:
            (Path(tmp) / name).symlink_to((checkpoint / name).resolve())
        write(
            Path(tmp) / "checkpoint_admission.json",
            dict(
                model_id=model["id"],
                revision=model["revision"],
                license="Apache-2.0",
                artifacts=model["artifacts"],
            ),
        )
        pipeline = ChronosSmallAdapter.load_cpu(tmp).pipeline
    fitted = time.perf_counter()
    inputs = [np.asarray([r[-1] for r in past], dtype=np.float32) for _, past, _ in panel]
    quantiles, _ = pipeline.predict_quantiles(
        inputs,
        prediction_length=30,
        context_length=90,
        quantile_levels=[0.5],
        cross_learning=False,
        batch_size=32,
    )
    predicted = time.perf_counter()
    forecasts = []
    for (project, past, _), result in zip(panel, quantiles, strict=True):
        context = [r[-1] for r in past]
        for horizon in HORIZONS:
            points = baseline(context, horizon)
            q50 = float(result[0, horizon - 1, 0])
            if not math.isfinite(q50):
                raise ValueError("Nonfinite forecast")
            points["chronos"] = max(0, q50)
            forecasts.append(
                dict(project=project, horizon=horizon, origin=past[-1][1], input=digest(past), points=points)
            )
    seal = digest(forecasts)
    rows = []
    observed = [future[h - 1] for _, _, future in panel for h in HORIZONS]
    for record, target in zip(forecasts, observed, strict=True):
        rows.append(dict(record, endpoint=target[1], components=target[-2], actual=target[-1]))
    scores = {
        project: {
            str(h): measure(
                [r for r in rows if r["horizon"] == h and (project == "pooled" or r["project"] == project)]
            )
            for h in HORIZONS
        }
        for project in [*projects, "pooled"]
    }
    return dict(
        database=DATABASE,
        counts={k: len(v) for k, v in projects.items()},
        checkpoint=model,
        forecast_hash=seal,
        metrics=scores,
        predictions=rows,
        preparation_seconds=fitted - start,
        inference_seconds=predicted - fitted,
        rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    import gzip

    from ..harness import canonical

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    receipt = run(args.db, args.checkpoint)
    print(receipt["metrics"]["pooled"])
    args.out.write_bytes(gzip.compress(canonical(receipt), mtime=0))
