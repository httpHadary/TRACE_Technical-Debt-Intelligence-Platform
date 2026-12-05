"""Data-only commands. There is intentionally no model or scanner command."""
import argparse
from dataclasses import asdict, fields
import csv
from io import StringIO
import json
import hashlib
from pathlib import Path
from .adapters.v2 import read_only_database, source_audit, churn_audit, candidate_identity_audit
from .adapters.sonar_archive import read_archive
from .admission import PastStore, UnmeasuredOrigin
from .contracts import analyzer_domain, canonical, digest, utc, iso, Observation
from contracts import read_json
from .features import build_features, prediction_input, FEATURE_CONTRACT, FEATURES
from .git_events import GitArchive, OutsideRefEvidence
from .inventory import discover_local_sources, exposure_inventory
from .io import publish, file_sha256
from .registry import PILOT_TARGETS
from .targets import origin_identity, target_status, TARGET_CONTRACT, ORIGIN_FIELDS, LABEL_FIELDS


def csv_bytes(rows, fields):
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def build_archive(study_path, domain_path, index_path, archive, git_path, cutoffs_path, output):
    paths = list(map(Path, (study_path, domain_path, index_path, cutoffs_path)))
    raw_configs = [p.read_bytes() for p in paths]
    registration, manifest, index, cutoffs = [json.loads(data) for data in raw_configs]
    cutoffs = [iso(utc(c)) for c in cutoffs]
    if not cutoffs or len(cutoffs) != len(set(cutoffs)):
        raise ValueError("Unique preregistered origins required")
    if registration["reserved_role"] != "development":
        raise ValueError("Phase5.1 archive pilot is development-only")
    output_path = Path(output).resolve()
    if any(output_path.is_relative_to(Path(p).resolve()) for p in (archive, git_path)):
        raise ValueError("New artifacts must be outside immutable source archives/Git")
    source_hashes = {name: hashlib.sha256(data).hexdigest() for name, data in zip(("study", "domain", "index", "cutoffs"), raw_configs)}
    domain = analyzer_domain(manifest)
    lineage = GitArchive(git_path, registration["tip_sha"], registration["branch_reference_observed_at"])
    observations = read_archive(archive, index)
    store = PastStore(registration, domain, lineage, observations)
    features, origins, labels, attempts = [], [], [], []
    # Features are completed before the independent endpoint builder is called.
    for cutoff in sorted(cutoffs):
        try:
            record = build_features(store, cutoff)
        except (UnmeasuredOrigin, OutsideRefEvidence) as exc:
            attempts.append({"origin_utc": cutoff, "status": "EXCLUDED", "reason": type(exc).__name__})
            continue
        prediction_input(record, expected_cutoff=cutoff)
        attempts.append({"origin_utc": cutoff, "status": "ADMITTED", "reason": None})
        features.append(record)
        origins.extend(origin_identity(store, cutoff, h) for h in (30, 60, 90))
    for origin in origins:
        labels.append(target_status(origin, store))
    snapshots, measures, languages = [], [], []
    for obs in observations:
        snapshot = asdict(obs)
        del snapshot["measures"], snapshot["languages"], snapshot["production_paths"]
        snapshot["observation_id"] = obs.observation_id
        snapshots.append(snapshot)
        for key, measure in sorted(obs.measures.items()):
            measures.append(dict(observation_id=obs.observation_id, metric_key=key,
                                 metric_semantics=manifest["metric_semantics"] if key == "sqale_index" else "native_" + key,
                                 scope_id=obs.scope_id, language_key="all", raw_metric_key=key,
                                 source_ref=obs.source_id, **asdict(measure)))
        for key, value in sorted(obs.languages.items()):
            languages.append(dict(observation_id=obs.observation_id, language_key=key, analyzed_ncloc=value,
                                  analyzer_plugin_key=next((p["key"] for p in manifest["plugins"] if p["language"] == key), "UNVERIFIED"),
                                  coverage_status="MEASURED_NCLOC_NOT_DEBT_SHARE"))
    feature_rows = [dict(context_id=f["context_id"], origin_utc=f["origin_utc"],
                         **prediction_input(f, expected_cutoff=f["origin_utc"])) for f in features]
    from datetime import timedelta
    admitted_cutoffs = [f["origin_utc"] for f in features]
    events = lineage.events(iso(min(map(utc, admitted_cutoffs)) - timedelta(days=90)), iso(max(map(utc, admitted_cutoffs)))) if admitted_cutoffs else []
    event_rows = []
    positions = {c.sha: i for i, c in enumerate(lineage.commits)}
    for event in events:
        commit = lineage.by_sha[event["commit_sha"]]
        row = dict(event, paths=canonical(event["paths"]).decode(), repository_id=registration["repository_id"],
                   family_id=registration["family_id"], first_parent_sha=commit.parents[0] if commit.parents else None,
                   ancestry_index=positions[commit.sha], is_merge=len(commit.parents) > 1,
                   additions=None, removals=None, delta_status="F2_DISABLED", raw_source_ref=lineage.identity)
        event_rows.append(row)
    artifacts = {"feature_evidence.jsonl": b"".join(canonical(r) + b"\n" for r in features),
                 "origin_admission.json": attempts,
                 "features.csv": csv_bytes(feature_rows, ["context_id", "origin_utc"] + [k for n in FEATURES for k in (n, n + "__missing")]),
                 "analysis_snapshots.csv": csv_bytes(snapshots, [f.name for f in fields(Observation) if f.name not in ("measures", "languages", "production_paths")] + ["observation_id"]),
                 "measurements.csv": csv_bytes(measures, ("observation_id", "metric_key", "metric_semantics", "scope_id", "language_key", "raw_metric_key", "source_ref", "value", "status", "reason", "unit")),
                 "language_coverage.csv": csv_bytes(languages, ("observation_id", "language_key", "analyzed_ncloc", "analyzer_plugin_key", "coverage_status")),
                 "source_provenance.json": {"payloads": index, "lineage_identity": lineage.identity},
                 "git_events.csv": csv_bytes(event_rows, ("commit_sha", "state_utc", "available_utc", "paths", "event_id",
                    "repository_id", "family_id", "first_parent_sha", "ancestry_index", "is_merge", "additions", "removals", "delta_status", "raw_source_ref")),
                 "cohorts.json": {"role": registration["reserved_role"], "family_id": registration["family_id"],
                                  "forecast_ids": sorted(o["forecast_id"] for o in origins), "confirmatory_enrollment": False},
                 "forecast_origins.csv": csv_bytes(origins, ORIGIN_FIELDS),
                 "forecast_labels.csv": csv_bytes(labels, LABEL_FIELDS),
                 "repository_registry.json": registration, "analyzer_domains.json": domain,
                 "readiness.json": {"schema_version": 2, "feature_contexts": len(features), "excluded_origins": len(cutoffs) - len(features),
                                    "status": "DATA_CONTRACTS_READY" if features else "BLOCKED_NO_MEASURED_ORIGINS",
                                    "distinct_states": len({o.commit_sha for o in observations}),
                                    "distinct_analyses": len(observations),
                                    "label_statuses": {s: sum(l["label_status"] == s for l in labels) for s in sorted({l["label_status"] for l in labels})},
                                    "F2_enabled": False}}
    return publish(output, artifacts, {"source_hashes": source_hashes, "lineage_identity": lineage.identity,
                                      "feature_contract_id": FEATURE_CONTRACT, "target_contract_id": TARGET_CONTRACT})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit-legacy")
    audit.add_argument("--db", required=True)
    audit.add_argument("--sha256", required=True)
    audit.add_argument("--git-sources", required=True, help="JSON PROJECT_ID -> existing Git checkout")
    audit.add_argument("--output", required=True)
    local = sub.add_parser("inventory-local")
    local.add_argument("--root", action="append", required=True)
    local.add_argument("--output", required=True)
    local.add_argument("--exposure-records", help="Additional metadata-only prior-family identities and source refs")
    local.add_argument("--exclude", action="append", default=[], help="Exclude model/frozen/output roots from metadata search")
    archive = sub.add_parser("build-archive")
    for name in ("study", "domain", "index", "archive", "git", "cutoffs", "output"):
        archive.add_argument("--" + name, required=True)
    native = sub.add_parser('ingest-native-project', help='Verify archived project aggregates against existing local Git; no scans')
    for name in ('index', 'archive', 'git', 'target', 'output'):
        native.add_argument('--' + name, required=True)
    cfi = sub.add_parser('cfamily-inventory', help='Build CFamily inventory v2 from an existing Git tree; no build or scan')
    cfi.add_argument('--git', required=True)
    cfi.add_argument('--revision', required=True)
    cfi.add_argument('--root', action='append', required=True)
    cfi.add_argument('--exclude', action='append', default=[])
    cfi.add_argument('--output', required=True)
    cfa = sub.add_parser('cfamily-analyze', help='Validate supplied CFamily coverage/findings; no build or scanner')
    for name in ('inventory', 'build', 'coverage', 'output'):
        cfa.add_argument('--' + name, required=True)
    cfa.add_argument('--cppcheck-executable')
    cfa.add_argument('--cppcheck-version')
    cfa.add_argument('--tool-root')
    cfa.add_argument('--tool-path', action='append', default=[])
    cfa.add_argument('--cppcheck-include', action='append', default=[])
    cfa.add_argument('--cppcheck-define', action='append', default=[])
    cfa.add_argument('--cppcheck-platform')
    cfa.add_argument('--cochange', help='JSON list of historical changed-path lists; evidence only, no Git execution')
    cfa.add_argument('--syntax-git', help='Existing local Git repository holding the exact inventory revision')
    cfa.add_argument('--syntax-path', action='append', default=[],
                     help='Selected inventory paths whose exact Git blobs should be parsed')
    standalone = sub.add_parser('cfamily-analyze-files', help='Analyze caller-supplied CFamily files without a repository/build; no scan or build')
    standalone.add_argument('--source', action='append', required=True,
                            help='PATH=FILE maps a safe repository-relative name to an input file')
    standalone.add_argument('--header-language', action='append', default=[],
                            help='PATH=c or PATH=cpp only when explicit TU context resolved the header')
    standalone.add_argument('--cppcheck-executable')
    standalone.add_argument('--cppcheck-version')
    standalone.add_argument('--repository-id', default='standalone')
    standalone.add_argument('--output', required=True)
    publish_analysis = sub.add_parser('cfamily-publish-analysis', help='Publish a verified preliminary artifact into a persistence API registry')
    publish_analysis.add_argument('--analysis', required=True)
    publish_analysis.add_argument('--registry', required=True)
    args = parser.parse_args(argv)
    if args.command == 'ingest-native-project':
        from .native_project import ingest, output_outside_sources
        output_outside_sources(args.output, args.archive, args.git)
        source = ingest(args.index, args.archive, args.git, args.target)
        with Path(args.output).open('xb') as stream:
            stream.write(canonical(source) + b'\n')
    elif args.command == 'cfamily-inventory':
        from .preflight import cfamily_inventory_v2
        output = Path(args.output).resolve()
        if output.exists() or output.is_relative_to(Path(args.git).resolve()):
            raise ValueError('New CFamily inventory output required')
        result = cfamily_inventory_v2(args.git, args.revision, args.root, args.exclude)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('xb') as stream:
            stream.write(canonical(result) + b'\n')
    elif args.command == 'cfamily-analyze':
        from .cfamily_analysis import analyze
        inventory = read_json(args.inventory)
        build = read_json(args.build)
        syntax_sources = None
        if args.syntax_path:
            if not args.syntax_git:
                raise ValueError('--syntax-git is required with --syntax-path')
            from .git_events import git
            entries = {row['path']: row for row in inventory['entries']}
            syntax_sources = {}
            total_size = 0
            if len(args.syntax_path) > 256:
                raise ValueError('At most 256 selected syntax paths')
            if len(set(args.syntax_path)) != len(args.syntax_path):
                raise ValueError('Duplicate selected syntax path')
            expected_tree = inventory.get('source_tree_sha')
            expected_revision = inventory.get('revision')
            if not expected_tree or not expected_revision:
                raise ValueError('Syntax extraction requires revision/tree-bound inventory')
            if (git(args.syntax_git, 'rev-parse', f'{expected_revision}^{{tree}}').decode().strip() != expected_tree):
                raise ValueError('Syntax Git repository does not contain the exact inventory revision/tree')
            for path in sorted(set(args.syntax_path)):
                from contracts import source_path
                source_path(path)
                row = entries.get(path)
                if (row is None or not row.get('in_scope') or not row.get('analyzer_language')
                        or row.get('binary') is True or row.get('object_type', 'blob') != 'blob'
                        or row.get('mode', '100644') not in ('100644', '100755')):
                    raise ValueError('Syntax path must be an in-scope regular CFamily Git blob')
                raw = git(args.syntax_git, 'cat-file', 'blob', row['git_object_id'])
                total_size += len(raw)
                if total_size > 20_000_000:
                    raise ValueError('Selected syntax blob budget exceeded')
                syntax_sources[path] = raw
        output = Path(args.output).resolve()
        if output.exists():
            raise ValueError('New CFamily analysis output required')
        output.parent.mkdir(parents=True, exist_ok=True)
        result = analyze(inventory, build, read_json(args.coverage),
                         tool_executable=args.cppcheck_executable,
                         tool_version=args.cppcheck_version, tool_paths=args.tool_path,
                         tool_cwd=args.tool_root, syntax_sources=syntax_sources,
                         cppcheck_include_paths=args.cppcheck_include,
                         cppcheck_defines=args.cppcheck_define,
                         cppcheck_platform=args.cppcheck_platform,
                         historical_changes=read_json(args.cochange) if args.cochange else ())
        with output.open('xb') as stream:
            stream.write(canonical(result) + b'\n')
    elif args.command == 'cfamily-analyze-files':
        from .cfamily_analysis.syntax import standalone_analysis
        from .cfamily_analysis.evidence import make_artifact
        from contracts import source_path
        sources = {}
        for item in args.source:
            if '=' not in item:
                raise ValueError('Each --source must be PATH=FILE')
            virtual, actual = item.split('=', 1)
            source_path(virtual)
            if virtual in sources:
                raise ValueError('Duplicate standalone virtual source path')
            path = Path(actual)
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 20_000_000:
                raise ValueError('Bounded regular standalone source file required')
            sources[virtual] = path.read_bytes()
        header_languages = {}
        for item in args.header_language:
            try: path, language = item.rsplit('=', 1)
            except ValueError as exc: raise ValueError('Header language must be PATH=c or PATH=cpp') from exc
            if path in header_languages:
                raise ValueError('Duplicate header language context')
            header_languages[path] = language
        analysis = standalone_analysis(sources, repository_id=args.repository_id,
            header_languages=header_languages,
            cppcheck_executable=args.cppcheck_executable, cppcheck_version=args.cppcheck_version)
        output = Path(args.output).resolve()
        if output.exists() or output.is_symlink():
            raise ValueError('New standalone analysis output required')
        artifact = make_artifact(args.repository_id, analysis)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('xb') as stream:
            stream.write(canonical(artifact) + b'\n')
    elif args.command == 'cfamily-publish-analysis':
        from .cfamily_analysis.evidence import validate_artifact, publish_artifact
        artifact = validate_artifact(read_json(args.analysis))
        result = publish_artifact(args.registry, artifact['repository_id'], artifact['analysis'])
        print(json.dumps(result, sort_keys=True))
    elif args.command == "audit-legacy":
        sources = json.loads(Path(args.git_sources).read_text())
        with read_only_database(args.db, args.sha256) as con:
            evidence = source_audit(con)
            churn = churn_audit(con, sources)
            identities = candidate_identity_audit(con, args.sha256)
        publish(args.output, {"legacy_source_audit.json": evidence, "churn_diagnostics.json": churn,
                             "legacy_identity_audit.json": identities},
                {"source_sha256": args.sha256, "source_license": "CC-BY-NC-SA-4.0",
                 "source_url": "https://github.com/clowee/The-Technical-Debt-Dataset/releases/tag/2.0.1",
                 "git_sources_sha256": file_sha256(args.git_sources)})
    elif args.command == "inventory-local":
        out = Path(args.output).resolve()
        if any(out.is_relative_to(Path(r).resolve()) for r in args.root) and not any(out.is_relative_to(Path(r).resolve()) for r in args.exclude):
            raise ValueError("Inventory output inside search roots must have an explicit excluded ancestor")
        evidence = discover_local_sources(args.root, excluded_roots=args.exclude)
        records = json.loads(Path(args.exposure_records).read_text()) if args.exposure_records else []
        for repo in evidence["git_repositories"]:
            records.append({"identity": repo["canonical_url"], "source_ref": "local_git_metadata"})
        for registry in evidence["exposure_registries"]:
            for row in registry["identities"]:
                for key in ("repository", "repository_id", "repo", "url"):
                    if row.get(key):
                        records.append({"identity": row[key], "source_ref": registry["sha256"]})
                        break
        publish(args.output, {"local_inventory.json": evidence,
                             "exposure_inventory.json": exposure_inventory(records),
                             "pilot_readiness.json": {"targets": list(PILOT_TARGETS), "admitted": [],
                                                      "status": "PARTIAL/BLOCKED_NONJAVA_DATA"}},
                {"search": "explicit_local_roots_only_no_network_no_scans"})
    else:
        build_archive(args.study, args.domain, args.index, args.archive, args.git, args.cutoffs, args.output)
    return 0
