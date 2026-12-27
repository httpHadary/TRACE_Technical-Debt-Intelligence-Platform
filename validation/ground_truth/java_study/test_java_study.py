"""Offline regression gates. Only Java examples are parsed or compiled."""

import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.file_risk import java_migrations
from app.file_risk.java_history import ChangeIndex
from app.file_risk.java_review import peers, review
from app.satd.java_admissions import candidates

from ..harness import digest, read
from .dependencies import reach
from .forecast import windows
from .history import measure
from .repairs import HERE, matched, summary


class JavaContracts(unittest.TestCase):
    def test_snapshot_isolation(self):
        from app.file_risk.java_inspect import ReviewSession

        source = {"Test.java": b"class Test {\n // FIXME cache miss\n}"}
        first = ReviewSession(source)
        source["Test.java"] = b"class Test {}"
        second = ReviewSession(source)
        self.assertNotEqual(first.snapshot, second.snapshot)
        self.assertTrue(first.query("Test.java", 2)["file_markers"])
        self.assertFalse(second.query("Test.java", 1)["file_markers"])

    def test_interactive_java_evidence(self):
        from app.file_risk.java_inspect import inspect

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Owner.java").write_text("class Owner { static void touch(){} }")
            (root / "Use.java").write_text("""class Use {
                // TODO replace temporary mapping
                void one() { Owner.touch(); Owner.touch(); }
                void two() { Owner.touch(); Owner.touch(); }
                String ignored = "FIXME";
            }""")
            result = inspect(root, "Use.java", 3, compiler=True)
            self.assertEqual(result["peer_groups"], 1)
            self.assertEqual([e["start_line"] for e in result["file_markers"]], [2])
            self.assertEqual(result["compiler"]["direct_dependencies"], {"Owner.java": 4})
            with self.assertRaises(ValueError):
                inspect(root, "../Use.java", 1)

    def test_real_principal_calculation(self):
        from prediction.forecasting_mvp.persistence_flow import total

        data = json.loads(gzip.decompress((HERE / "evidence/forecast.json.gz").read_bytes()))
        keys = ("maintainability", "reliability", "security")
        for row in data["predictions"]:
            values = dict(zip(keys, row["components"], strict=True))
            self.assertEqual(total(values), row["actual"])
        self.assertIsNone(total(dict(values, security=None)))

    def test_exposure_excludes_retired_paths(self):
        from collections import defaultdict

        import numpy as np

        from .calibration import counts, estimate, score

        history = [
            ("a", defaultdict(set, M={"a", "b"})),
            ("b", defaultdict(set, D={"a"})),
            ("c", defaultdict(set, M={"a"})),
        ]
        self.assertEqual(counts(("a", "b"), history), (1, 1))
        sample = np.array([[2, 1], [2, 0]])
        p = estimate(sample, 2)
        self.assertEqual(p.tolist(), [0.375, 0.125])
        self.assertAlmostEqual(score(sample, p)["brier"], (0.625**2 + 0.375**2 + 2 * 0.125**2) / 4)

    def test_replay_sensitivity(self):
        from .verify import stable

        prior = dict(rank=1, seconds=3.5, skipped=[])
        self.assertEqual(stable(prior), stable(dict(prior, seconds=5)))
        self.assertNotEqual(stable(prior), stable(dict(prior, skipped=["Use.java"])))
        self.assertNotEqual(stable(prior), stable(dict(prior, rank=2)))

    def test_repeated_in_one_method(self):
        raw = b"""class Rules {
          void apply(boolean a) {
            if (a) {
              charge(order, fee); record(order, fee);
            } else {
              charge(invoice, due); record(invoice, due);
            }
          }
        }"""
        groups, coverage = review({"Rules.java": raw})
        self.assertEqual(coverage["methods"], 1)
        self.assertEqual(len(peers(groups, "Rules.java", 4)), 1)
        self.assertEqual([s["start"] for s in groups[0]["sites"]], [4, 6])
        for changed in [b"record(due, invoice)", b"waive(invoice, due)"]:
            self.assertFalse(review({"Rules.java": raw.replace(b"record(invoice, due)", changed)})[0])

    def test_distinct_witnesses(self):
        one = dict(path="A.java", start=1, end=4)
        self.assertFalse(matched(dict(sites=[one]), [one, one]))
        self.assertFalse(matched(dict(sites=[one, dict(one, start=2)]), [one, dict(one, start=2)]))
        self.assertFalse(
            matched(dict(sites=[one, dict(one, path="B.java")]), [one, dict(one, path="B.java", end=5)])
        )
        self.assertAlmostEqual(summary([None, 1, 2])["mrr"], 0.5)

    def test_original_comment_and_prose_boundary(self):
        code = """class T {
          // TODO implement caching
          //      when the values stabilize
          // T cache();
          String literal = "TODO unrelated";
        }"""
        spans = list(candidates(code))
        self.assertEqual({(s["start_line"], s["end_line"]) for s in spans}, {(2, 2), (2, 3), (2, 4)})
        self.assertTrue(all(s["context_end"] == 4 for s in spans))

    def test_causal_recommendations_and_delete(self):
        idx = ChangeIndex()
        paths = ["api/A.java", "lib/B.java", "api/C.java"]
        idx.observe(paths[:2])
        idx.observe([paths[2]])
        self.assertEqual(idx.rank(paths, "joint_directory", paths[0])[0], paths[1])
        idx.observe([], [paths[1]])
        idx.observe([paths[1]])
        self.assertEqual(idx.rank(paths, "joint_directory", paths[0])[0], paths[2])
        self.assertEqual(measure(paths, {paths[1]})["mrr"], 0.5)

    def test_reverse_paths_exclude_self(self):
        self.assertEqual(
            reach({("client", "service"), ("service", "data"), ("data", "service")}),
            {("client", "service"), ("client", "data"), ("service", "data"), ("data", "service")},
        )

    def test_no_deprecated_text_or_string_confusion(self):
        with TemporaryDirectory() as temp:
            Path(temp, "Use.java").write_text("""class Use {
              Object old(Class<?> c) throws Exception { return c.newInstance(); }
              Object current(Class<?> c) throws Exception { return c.getDeclaredConstructor().newInstance(); }
              String text = "new Double(6)";
              /* Integer x = new Integer(6); */
              Integer boxed = new Integer(6);
              Integer current = Integer.valueOf(7);
            }""")
            coverage, calls, _ = java_migrations.scan(temp)
            self.assertEqual(coverage["errors"], 0)
            self.assertEqual(
                [(c["line"], c["symbol"]) for c in java_migrations.findings(calls)],
                [(2, java_migrations.RULE), (6, "java.lang.Integer.<init>")],
            )
            self.assertTrue(any(c["symbol"] == java_migrations.REPLACEMENT for c in calls))

    def test_crash_reports_missing_files(self):
        with TemporaryDirectory() as temp:
            Path(temp, "Example.java").write_text("class Example {}")
            stats, facts, _ = java_migrations.isolate_failure(Path(temp), None)
            self.assertEqual(stats["skipped"], ["Example.java"])
            self.assertEqual(facts, [])

    def test_forecast_future_separation(self):
        contexts = list(windows({"project": list(range(240))}))
        self.assertEqual([(p[-1], f[0], f[-1]) for _, p, f in contexts], [(89, 90, 119), (209, 210, 239)])
        data = json.loads(gzip.decompress((HERE / "evidence/forecast.json.gz").read_bytes()))
        predictions = []
        for row in data["predictions"]:
            self.assertNotEqual(row["origin"], row["endpoint"])
            self.assertEqual(sum(row["components"]), row["actual"])
            predictions.append(
                {k: v for k, v in row.items() if k not in ("actual", "components", "endpoint")}
            )
        self.assertEqual(digest(predictions), data["forecast_hash"])

    def test_reported_errors_from_individual_observations(self):
        from math import fsum, sqrt

        data = json.loads(gzip.decompress((HERE / "evidence/forecast.json.gz").read_bytes()))
        for project, metrics in data["metrics"].items():
            for horizon, report in metrics.items():
                cases = [
                    row
                    for row in data["predictions"]
                    if (project == "pooled" or row["project"] == project) and row["horizon"] == int(horizon)
                ]
                self.assertEqual(len(cases), report["n"])
                self.assertEqual(len({(r["project"], r["endpoint"]) for r in cases}), len(cases))
                for method in ("chronos", "persistence", "recent_mean", "drift"):
                    errors = [r["actual"] - r["points"][method] for r in cases]
                    self.assertAlmostEqual(fsum(map(abs, errors)) / len(errors), report[method]["mae"])
                    self.assertAlmostEqual(
                        sqrt(fsum(e**2 for e in errors) / len(errors)), report[method]["rmse"]
                    )

    def test_migration_receipts_require_bound_replacement(self):
        for name in ("migration", "wrapper"):
            for split in ("validation", "evaluation"):
                report = read(HERE / "evidence" / f"{name}-{split}.json")
                observed = 0
                for case in report["results"]:
                    for old, new in zip(case["before"]["sites"], case["after"]["sites"], strict=True):
                        symbols = {s["symbol"] for s in old["symbols"] if s["status"] != "CURRENT"}
                        targets = {s["symbol"] for s in new["symbols"] if s["status"] == "CURRENT"}
                        for symbol in symbols:
                            expected = (
                                "java.lang.reflect.Constructor.newInstance"
                                if name == "migration"
                                else symbol.removesuffix(".<init>") + ".valueOf"
                            )
                            if expected in targets and symbol not in {s["symbol"] for s in new["symbols"]}:
                                observed += 1
                                break
                self.assertEqual(observed, report["pooled"]["verified_transition"])

    def test_population_isolation(self):
        cohorts = {}
        for filename in ["migrations.json", "repairs.json", "wrappers.json"]:
            for c in read(HERE / filename):
                self.assertEqual(cohorts.setdefault(c["project"].lower(), c["partition"]), c["partition"])
                self.assertNotEqual(c["after"], c["before"])
        audit = read(HERE / "evidence/audit.json")
        self.assertFalse(audit["project_overlap"])
        self.assertEqual(audit["preimages"]["exact_overlap"], 0)
        self.assertEqual(sum(row["kind"] == "generated_text" for row in audit["wrapper_units"]), 2)
        self.assertEqual(sum(row["kind"] == "comment" for row in audit["wrapper_units"]), 1)


if __name__ == "__main__":
    unittest.main()
