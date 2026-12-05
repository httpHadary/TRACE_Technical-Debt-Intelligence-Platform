"""Strict, additive CFamily archive admission and persistence adapter.

This module is deliberately separate from ``native_project``.  The latter is
the frozen native archive v1 lane and rejects CFamily input; this versioned lane
requires licensed CFamily entitlement, explicit build mode and complete
analyzer scope before any project aggregate is admitted.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

from contracts import read_json, source_path, safe_id
from prediction.forecasting_mvp.io import artifact_path
from prediction.forecasting_mvp.persistence_flow import exact, numeric, provenance, utc, HORIZONS
from prediction.forecasting_multilanguage.contracts import analyzer_domain, digest, hash_id, revision
from prediction.forecasting_multilanguage.git_events import GitArchive, git
from prediction.forecasting_multilanguage.cfamily_analysis.inventory import build_inventory, reconcile_scope
from prediction.forecasting_multilanguage.cfamily_analysis.compile_db import validate_build_evidence
from prediction.forecasting_multilanguage.cfamily_analysis.inventory import HEADER_SUFFIXES

OTHER_LANGUAGES = {'py', 'js', 'ts'}

ARCHIVE_VERSION = 'native.cfamily.archive.v2'
SOURCE_VERSION = 'persistence.observations.cfamily.v1'
ACTUAL_VERSION = 'persistence.actuals.cfamily.v1'
UNIT = 'estimated_remediation_minutes'
TARGETS = {'native_sqale_index_minutes': ('sqale_index',),
           'native_total_principal_minutes': ('sqale_index', 'reliability_remediation_effort', 'security_remediation_effort')}
METRICS = ('sqale_index', 'reliability_remediation_effort', 'security_remediation_effort')
FILE_METRICS = METRICS
ROLES = ('measures', 'inventory', 'coverage', 'files', 'scanner', 'ce',
         'build', 'entitlement', 'findings', 'graph')
BINDING = ('project_key', 'analysis_id', 'revision', 'source_tree_sha')
CFAMILY_SCOPE_STATUS = ('ANALYZED_TRANSLATION_UNIT', 'INCLUDED_HEADER')


def file_measure_digest(*, path, scope_status, snapshot_utc, binding, measures):
    """Canonical integrity digest for one per-file measure snapshot."""
    return digest(dict(path=path, language='cpp', scope_status=scope_status,
                       snapshot_utc=snapshot_utc, binding={k: binding[k] for k in BINDING},
                       measures=measures))


def language(path):
    """C-family inventory language key; C and C++ remain shared ``cpp``."""
    from prediction.forecasting_multilanguage.cfamily_analysis.inventory import classify_path
    cfamily = classify_path(path)['analyzer_language']
    if cfamily:
        return cfamily
    from .native_project import language as original_language
    return original_language(path)


def scoped(path, scope):
    return (any(root == '.' or path == root or path.startswith(root.rstrip('/') + '/') for root in scope['roots'])
            and not any(path == p or path.startswith(p.rstrip('/') + '/') for p in scope['excluded_paths']))


def registration(value):
    exact(value, ('repository_id', 'family_id', 'canonical_url', 'tip_sha',
                  'ref_observed_utc', 'declared_languages', 'scope'))
    safe_id(value['repository_id']); safe_id(value['family_id'])
    if not isinstance(value['canonical_url'], str) or not value['canonical_url'].startswith('https://') or '@' in value['canonical_url']:
        raise ValueError('Credential-free canonical HTTPS source claim required')
    revision(value['tip_sha']); utc(value['ref_observed_utc'])
    langs = value['declared_languages']
    if (not isinstance(langs, list) or not langs or len(langs) != len(set(langs))
            or 'cpp' not in langs or set(langs) - (OTHER_LANGUAGES | {'cpp'})):
        raise ValueError('CFamily requires shared cpp and supported source languages; compiled Java mixing requires separate build proof')
    scope = value['scope']
    exact(scope, ('roots', 'excluded_paths', 'review_status', 'reviewer'))
    if not isinstance(scope['roots'], list) or not scope['roots']:
        raise ValueError('Explicit CFamily scope roots required')
    for key in ('roots', 'excluded_paths'):
        if not isinstance(scope[key], list) or len(scope[key]) != len(set(scope[key])):
            raise ValueError('Unique explicit CFamily scope paths required')
        for path in scope[key]:
            if key != 'roots' or path != '.': source_path(path)
    if (scope['review_status'] != 'REVIEWED_NO_UNRESOLVED_GENERATED_VENDOR_OR_NONCODE'
            or not isinstance(scope['reviewer'], str) or not scope['reviewer'].strip()):
        raise ValueError('Explicit complete CFamily content/scope review claim required')
    return value


def _domain(manifest):
    domain = analyzer_domain(manifest)
    if domain['status'] != 'COMPLETE':
        raise ValueError('Incomplete CFamily analyzer domain: ' + ','.join(domain['missing_fields']))
    if manifest['metric_mode'] != 'STANDARD' or manifest['metric_semantics'] != 'native_standard_remediation_minutes':
        raise ValueError('Only STANDARD CFamily remediation minutes are supported; no MQR conversion')
    if manifest.get('build_mode') not in ('cfamily_compilation_database', 'cfamily_autoconfig'):
        raise ValueError('Explicit CFamily build mode required')
    edition = manifest.get('edition')
    if not isinstance(edition, str) or edition.strip().upper() not in ('DEVELOPER', 'SERVER DEVELOPER', 'ENTERPRISE', 'DATA CENTER'):
        raise ValueError('CFamily analyzer domain requires licensed Server Developer edition or higher')
    if manifest.get('analyzer_language') not in (None, 'cpp'):
        raise ValueError('CFamily analyzer language must remain shared cpp')
    if not any(p.get('language') == 'cpp' for p in manifest['plugins']):
        raise ValueError('Installed cpp analyzer plugin required')
    return domain


def _entitlement(value, manifest):
    exact(value, BINDING + ('edition', 'cfamily_entitled', 'license_evidence_sha256',
                            'license_evidence', 'plugin_key', 'plugin_version', 'verified_route'))
    if not isinstance(value['edition'], str) or value['edition'].strip().upper() not in ('DEVELOPER', 'SERVER DEVELOPER', 'ENTERPRISE', 'DATA CENTER'):
        raise ValueError('CFamily entitlement requires licensed Server Developer edition or higher')
    if value['cfamily_entitled'] is not True:
        raise ValueError('Licensed CFamily entitlement required')
    if value['edition'].strip().upper() != manifest['edition'].strip().upper():
        raise ValueError('CFamily entitlement/domain edition mismatch')
    hash_id(value['license_evidence_sha256'])
    if (not isinstance(value['license_evidence'], str) or not value['license_evidence'].strip()
            or hashlib.sha256(value['license_evidence'].encode()).hexdigest() != value['license_evidence_sha256']):
        raise ValueError('CFamily license evidence digest mismatch')
    if not all(isinstance(value[k], str) and value[k].strip() for k in ('plugin_key', 'plugin_version', 'verified_route')):
        raise ValueError('Complete CFamily plugin/license evidence required')
    if value['plugin_key'] not in {p['key'] for p in manifest['plugins'] if p['language'] == 'cpp'}:
        raise ValueError('Entitlement plugin is absent from analyzer domain')
    if value['plugin_version'] not in {p['version'] for p in manifest['plugins'] if p['key'] == value['plugin_key']}:
        raise ValueError('Entitlement plugin version differs from analyzer domain')
    return value


def _artifact_refs(entry, evidence):
    exact(entry, BINDING + ('state_utc', 'executed_utc', 'available_utc', 'retrieved_utc', 'artifacts'))
    if not all(isinstance(entry[k], str) and entry[k].strip() for k in ('project_key', 'analysis_id')):
        raise ValueError('CFamily project/analysis identity required')
    revision(entry['revision']); revision(entry['source_tree_sha'])
    for key in ('state_utc', 'executed_utc', 'retrieved_utc'): utc(entry[key])
    if not utc(entry['state_utc']) <= utc(entry['executed_utc']) <= utc(entry['retrieved_utc']):
        raise ValueError('Impossible CFamily measurement chronology')
    if entry['available_utc'] is not None and not utc(entry['executed_utc']) <= utc(entry['available_utc']) <= utc(entry['retrieved_utc']):
        raise ValueError('Impossible CFamily availability chronology')
    exact(entry['artifacts'], ROLES); exact(evidence, ROLES)
    docs = {}
    for role in ROLES:
        ref = entry['artifacts'][role]
        exact(ref, ('path', 'sha256')); source_path(ref['path']); hash_id(ref['sha256'])
        raw = evidence[role]
        if not isinstance(raw, str) or hashlib.sha256(raw.encode()).hexdigest() != ref['sha256']:
            raise ValueError('Archived CFamily payload digest mismatch: ' + role)
        from contracts import _unique_object
        docs[role] = json.loads(raw, object_pairs_hook=_unique_object,
                                parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        if not isinstance(docs[role], dict) or any(docs[role].get(k) != entry[k] for k in BINDING):
            raise ValueError('CFamily analysis/revision/tree/project mismatch: ' + role)
    return docs


def _inventory(doc, reg, entry):
    exact(doc, BINDING + ('git_files', 'source_files', 'headers', 'reviewed_paths', 'git_entries'))
    paths = doc['git_files']
    if not isinstance(paths, list) or not paths or paths != sorted(set(paths)):
        raise ValueError('Unique sorted complete CFamily Git inventory required')
    for path in paths: source_path(path)
    if doc['reviewed_paths'] != paths:
        raise ValueError('Complete CFamily Git content review required')
    git_entries = doc['git_entries']
    if not isinstance(git_entries, list) or [r.get('path') for r in git_entries] != paths:
        raise ValueError('Complete sorted CFamily Git object inventory required')
    for row in git_entries:
        exact(row, ('path', 'mode', 'object_type', 'git_object_id', 'binary'))
        if row['object_type'] != 'blob' or row['mode'] not in ('100644', '100755'):
            raise ValueError('Regular Git blobs required in complete CFamily inventory')
        revision(row['git_object_id'])
        if type(row['binary']) is not bool:
            raise ValueError('Explicit CFamily Git blob text/binary evidence required')
    scope = reg['scope']
    for path in scope['excluded_paths']:
        if not any(p == path or p.startswith(path.rstrip('/') + '/') for p in paths):
            raise ValueError('Excluded CFamily scope path absent from Git inventory')
    expected_sources = sorted(p for p in paths if scoped(p, scope) and language(p) in ('cpp',))
    expected_headers = sorted(p for p in paths if scoped(p, scope) and language(p) == 'cpp'
                             and PurePosixPath(p).suffix.lower() in HEADER_SUFFIXES)
    # Headers are in the same analyzer language; source-vs-header is inventory
    # metadata only.  The explicit lists keep the ambiguity visible.
    expected_nonheaders = sorted(p for p in expected_sources if p not in expected_headers)
    if doc['source_files'] != expected_nonheaders or doc['headers'] != expected_headers:
        raise ValueError('Complete CFamily source/header inventory mismatch')
    return paths, expected_nonheaders, expected_headers


def _coverage(doc, inventory_doc, build_doc):
    base = BINDING + ('mode', 'analyzer_status', 'translation_units',
                     'included_headers', 'complete', 'missing_context', 'coverage_sha256')
    exact(doc, base + (('other_analyzed_files',) if 'other_analyzed_files' in doc else ()))
    if doc['mode'] != ('COMPILATION_DATABASE' if build_doc['mode'] == 'COMPILATION_DATABASE' else 'AUTOCONFIG'):
        raise ValueError('CFamily coverage/build mode mismatch')
    coverage_input = dict(status=doc['analyzer_status'], complete=doc['complete'],
                          translation_units=doc['translation_units'], included_headers=doc['included_headers'],
                          missing_context=doc['missing_context'])
    rebuilt = reconcile_scope(inventory_doc, build_doc, coverage_input)
    if doc['coverage_sha256'] != rebuilt['coverage_sha256']:
        raise ValueError('CFamily coverage digest mismatch')
    if doc['complete'] is not True or rebuilt['status'] != 'COMPLETE':
        raise ValueError('Complete CFamily analyzer scope required')
    expected_other = [dict(path=row['path'], language=language(row['path']))
                      for row in inventory_doc['entries']
                      if row['in_scope'] and language(row['path']) is not None
                      and language(row['path']) != 'cpp']
    unsupported = {r['language'] for r in expected_other} - OTHER_LANGUAGES
    if unsupported:
        raise ValueError('Unsupported native mixed-language coverage: ' + ','.join(sorted(unsupported)))
    if doc.get('other_analyzed_files', []) != expected_other:
        raise ValueError('Complete mixed-language analyzed source coverage required')
    rebuilt['other_analyzed_files'] = expected_other
    other_paths = {row['path'] for row in expected_other}
    rebuilt['outside_analyzer_scope'] = [p for p in rebuilt['outside_analyzer_scope'] if p not in other_paths]
    return rebuilt


def _measure_number(value):
    if isinstance(value, str):
        if not re.fullmatch(r'(?:0|[1-9][0-9]*)(?:\.[0-9]+)?', value):
            raise ValueError('Invalid CFamily numeric measure')
        value = float(value)
    return numeric(value, nullable=True)


def _project_measures(doc, entry, coverage):
    exact(doc, BINDING + ('component',))
    exact(doc['component'], ('key', 'qualifier', 'measures'))
    if doc['component']['key'] != entry['project_key'] or doc['component']['qualifier'] != 'TRK':
        raise ValueError('CFamily project aggregate required; file debt forbidden')
    raw = {}
    if not isinstance(doc['component']['measures'], list): raise ValueError('CFamily project measures list required')
    for row in doc['component']['measures']:
        exact(row, ('metric', 'value', 'unit'))
        if row['metric'] in raw or row['metric'] not in METRICS + ('ncloc', 'ncloc_language_distribution'):
            raise ValueError('Unsupported or duplicate CFamily project metric')
        expected_unit = UNIT if row['metric'] in METRICS else 'lines' if row['metric'] == 'ncloc' else 'native_language_distribution'
        if row['unit'] != expected_unit:
            raise ValueError('CFamily project metric unit mismatch')
        raw[row['metric']] = row['value']
    from prediction.forecasting_multilanguage.registry import language_distribution
    distribution = raw.get('ncloc_language_distribution')
    if not isinstance(distribution, str): raise ValueError('Native language distribution string required')
    languages, errors = language_distribution(distribution)
    expected_languages = {'cpp'} | {row['language'] for row in coverage['other_analyzed_files']}
    if errors or set(languages) != expected_languages:
        raise ValueError('Sonar distribution must match complete mixed coverage and shared cpp key')
    ncloc = _measure_number(raw.get('ncloc'))
    if ncloc is None or ncloc != sum(languages.values()):
        raise ValueError('CFamily NCLOC/distribution mismatch')
    if coverage['status'] != 'COMPLETE':
        raise ValueError('Missing required CFamily scope/context blocks project publication')
    measures = {key: {'value': _measure_number(raw.get(key)), 'unit': UNIT,
                      'status': 'OBSERVED' if raw.get(key) is not None else 'MISSING',
                      'reason': None if raw.get(key) is not None else 'SOURCE_MISSING'} for key in METRICS}
    return measures, languages


def _file_measures(doc, entry, coverage):
    exact(doc, BINDING + ('pagination_complete', 'snapshot_utc', 'files'))
    if doc['pagination_complete'] is not True: raise ValueError('Complete CFamily file pagination required')
    if not isinstance(doc['files'], list): raise ValueError('CFamily file measurement list required')
    snapshot = utc(doc['snapshot_utc'])
    if not utc(entry['executed_utc']) <= snapshot <= utc(entry['retrieved_utc']):
        raise ValueError('CFamily file snapshot chronology mismatch')
    expected = {row['path'] for row in coverage['files'] if row['status'] in CFAMILY_SCOPE_STATUS}
    scope_statuses = {row['path']: row['status'] for row in coverage['files']}
    if not doc['files']:
        return [], snapshot.strftime('%Y-%m-%dT%H:%M:%SZ')
    got, output = set(), []
    for row in doc['files']:
        exact(row, ('path', 'language', 'scope_status', 'measures', 'provenance'))
        path = row['path']
        source_path(path)
        if (path in got or row['language'] != 'cpp' or path not in expected
                or row['scope_status'] != scope_statuses[path]):
            raise ValueError('CFamily file scope/language mismatch')
        got.add(path)
        exact(row['provenance'], ('project_key', 'analysis_id', 'revision', 'source_tree_sha', 'snapshot_utc', 'measure_sha256'))
        if any(row['provenance'][k] != entry[k] for k in ('project_key', 'analysis_id', 'revision', 'source_tree_sha')) or utc(row['provenance']['snapshot_utc']) != snapshot:
            raise ValueError('CFamily file measure provenance mismatch')
        hash_id(row['provenance']['measure_sha256'])
        parsed = []
        seen_metrics = set()
        if not isinstance(row['measures'], list): raise ValueError('CFamily file measures list required')
        for measure in row['measures']:
            exact(measure, ('metric', 'value', 'unit'))
            if measure['metric'] not in FILE_METRICS or measure['metric'] in seen_metrics or measure['unit'] != UNIT:
                raise ValueError('Unsupported CFamily file measure/unit')
            seen_metrics.add(measure['metric'])
            parsed.append(dict(metric=measure['metric'], value=_measure_number(measure['value']), unit=UNIT))
        if seen_metrics != set(FILE_METRICS):
            raise ValueError('Complete CFamily standard file measures required')
        payload_hash = file_measure_digest(path=path, scope_status=row['scope_status'],
                                           snapshot_utc=doc['snapshot_utc'],
                                           binding=entry, measures=parsed)
        if row['provenance']['measure_sha256'] != payload_hash:
            raise ValueError('CFamily file measure digest mismatch')
        output.append(dict(path=path, language='cpp', scope_status=row['scope_status'], measures=parsed,
                           provenance=row['provenance']))
    if got != expected:
        raise ValueError('Complete analyzed CFamily file measurements required')
    return output, snapshot.strftime('%Y-%m-%dT%H:%M:%SZ')


def _analysis_artifact(doc, entry, kind, key):
    if not isinstance(doc, dict) or doc.get('version') is None:
        raise ValueError('CFamily analysis artifact version required: ' + kind)
    if any(doc.get(k) != entry[k] for k in BINDING):
        raise ValueError('CFamily analysis artifact binding mismatch: ' + kind)
    if not isinstance(doc.get(key), (dict, list)):
        raise ValueError('CFamily analysis artifact payload required: ' + kind)
    return doc


def _findings(doc, entry, inventory_paths, coverage):
    exact(doc, BINDING + ('version', 'status', 'tool', 'tool_version', 'findings',
                          'failures', 'missing_context'))
    if doc['version'] != 'cfamily.findings.v2' or doc['status'] not in ('SUCCESS', 'FAILED', 'PARTIAL', 'NOT_TESTED'):
        raise ValueError('Unsupported CFamily findings status/version')
    if not isinstance(doc['tool'], str) or not doc['tool']:
        raise ValueError('CFamily finding tool identity required')
    if doc['tool_version'] is not None and not isinstance(doc['tool_version'], str):
        raise ValueError('CFamily finding tool version must be explicit text or null')
    if not isinstance(doc['findings'], list) or not isinstance(doc['failures'], list) or not isinstance(doc['missing_context'], list):
        raise ValueError('CFamily findings/failure/context lists required')
    if doc['status'] == 'SUCCESS' and (not isinstance(doc['tool_version'], str) or not doc['tool_version'].strip()):
        raise ValueError('Successful CFamily finding tool version required')
    analyzed = {row['path'] for row in coverage['files'] if row['status'] in CFAMILY_SCOPE_STATUS}
    findings = []
    for row in doc['findings']:
        exact(row, ('rule', 'severity', 'file', 'line', 'message', 'tool_version'))
        if (not isinstance(row['rule'], str) or not row['rule'] or
                row['severity'] not in ('error', 'warning', 'style', 'performance', 'portability', 'information', 'note') or
                row['file'] not in inventory_paths or row['file'] not in analyzed or
                row['line'] is not None and (type(row['line']) is not int or row['line'] < 1) or
                not isinstance(row['message'], str) or not isinstance(row['tool_version'], str)):
            raise ValueError('Invalid CFamily finding rule/severity/location/version')
        findings.append(dict(row, tool=doc['tool']))
    if any(not isinstance(value, str) for value in doc['failures'] + doc['missing_context']):
        raise ValueError('CFamily failures and missing context must be explicit strings')
    return dict(version=doc['version'], status=doc['status'], tool=doc['tool'],
                tool_version=doc['tool_version'], findings=findings,
                failures=doc['failures'], missing_context=doc['missing_context'])


def _graph(doc, entry, paths):
    from prediction.forecasting_multilanguage.cfamily_analysis.graph import dependency_graph
    exact(doc, BINDING + ('version', 'graph'))
    if doc['version'] != 'cfamily.graph.evidence.v2':
        raise ValueError('Unsupported CFamily graph evidence version')
    payload = doc['graph']
    if not isinstance(payload, dict) or not {'nodes', 'edges', 'context'} <= set(payload):
        raise ValueError('CFamily dependency graph fields required')
    rebuilt = dependency_graph(nodes=payload['nodes'], edges=payload['edges'], context=payload['context'])
    if payload != rebuilt or set(payload['nodes']) != set(paths):
        raise ValueError('CFamily dependency graph identity/inventory mismatch')
    return payload


def _entry(entry, reg, manifest, evidence):
    docs = _artifact_refs(entry, evidence)
    inventory_doc = docs['inventory']
    paths, source_files, headers = _inventory(inventory_doc, reg, entry)
    build_doc = validate_build_evidence(docs['build'], revision=entry['revision'], source_tree_sha=entry['source_tree_sha'])
    if build_doc['mode'] == 'COMPILATION_DATABASE' and manifest['build_mode'] != 'cfamily_compilation_database':
        raise ValueError('CFamily domain/build mode mismatch')
    if build_doc['mode'] == 'AUTOCONFIG' and manifest['build_mode'] != 'cfamily_autoconfig':
        raise ValueError('CFamily domain/build mode mismatch')
    entitlement = _entitlement(docs['entitlement'], manifest)
    inventory = build_inventory(paths, repository_id=reg['repository_id'], revision=entry['revision'],
                                source_tree_sha=entry['source_tree_sha'], roots=reg['scope']['roots'],
                                excluded_paths=reg['scope']['excluded_paths'])
    expected_git_identity = (inventory_doc['revision'], inventory_doc['source_tree_sha'])
    if expected_git_identity != (entry['revision'], entry['source_tree_sha']):
        raise ValueError('CFamily inventory revision/tree binding mismatch')
    git_rows = {row['path']: row for row in inventory_doc['git_entries']}
    inventory['entries'] = [dict(row, mode=git_rows[row['path']]['mode'],
        object_type=git_rows[row['path']]['object_type'],
        git_object_id=git_rows[row['path']]['git_object_id'],
        binary=git_rows[row['path']]['binary']) for row in inventory['entries']]
    inventory['inventory_sha256'] = digest({k: v for k, v in inventory.items() if k != 'inventory_sha256'})
    # The archive inventory includes all Git paths, whereas the analysis helper
    # only needs the CFamily facts.  Its digest is not substituted for the
    # separately hashed archive artifact.
    coverage = _coverage(docs['coverage'], inventory, build_doc)
    measures, languages = _project_measures(docs['measures'], entry, coverage)
    if set(languages) != set(reg['declared_languages']):
        raise ValueError('Native mixed-language distribution/registration mismatch')
    from .native_project import _analyzers
    _analyzers(manifest, languages)
    file_measures, snapshot = _file_measures(docs['files'], entry, coverage)
    findings = _findings(docs['findings'], entry, set(paths), coverage)
    graph = _graph(docs['graph'], entry, paths)
    _analysis_artifact(docs['scanner'], entry, 'scanner', 'sensors')
    _analysis_artifact(docs['ce'], entry, 'ce', 'task')
    exact(docs['scanner'], BINDING + ('version', 'exit_code', 'sensors_complete', 'ce_task_id', 'sensors'))
    exact(docs['ce'], BINDING + ('version', 'task', 'status'))
    exact(docs['ce']['task'], ('id', 'status', 'analysisId', 'componentKey'))
    if (type(docs['scanner'].get('exit_code')) is not int or docs['scanner'].get('exit_code') != 0
            or docs['scanner'].get('sensors_complete') is not True
            or not isinstance(docs['scanner']['sensors'], list) or 'cpp' not in docs['scanner']['sensors']
            or not isinstance(docs['scanner'].get('ce_task_id'), str) or not docs['scanner']['ce_task_id']):
        raise ValueError('Successful CFamily scanner evidence required')
    if (docs['ce'].get('status') != 'SUCCESS' or docs['ce']['task'] != dict(
            id=docs['scanner']['ce_task_id'], status='SUCCESS', analysisId=entry['analysis_id'],
            componentKey=entry['project_key'])):
        raise ValueError('Successful CFamily CE evidence required')
    native = dict(project_key=entry['project_key'], analysis_id=entry['analysis_id'],
                  revision=entry['revision'],
                  source_tree_sha=entry['source_tree_sha'], scope_id=digest(reg['scope']),
                  domain_id=_domain(manifest)['domain_id'], analyzer_language='cpp',
                  build_mode=build_doc['mode'], entitlement=dict(edition=entitlement['edition'],
                  verified_route=entitlement['verified_route']), languages=languages,
                   programming_languages=sorted(languages), ancillary_languages=[],
                  file_measures=file_measures, file_measure_semantics='AUTHORITATIVE_SNAPSHOT_NOT_SUMMED',
                   findings=findings, graph=graph, coverage=coverage,
                  missingness=dict(outside_analyzer_scope=coverage['outside_analyzer_scope'],
                                   missing_context=coverage['missing_context']),
                   cache=dict(status='DISABLED', reason='GENUINE_PARITY_AND_PERFORMANCE_NOT_TESTED'),
                  snapshot_utc=snapshot,
                  source_evidence_sha256=digest(dict(entry=entry, evidence=evidence)),
                  artifact_hashes={k: entry['artifacts'][k]['sha256'] for k in ROLES},
                   project_measures=measures)
    from .cfamily_analysis.analysis import analyze
    native['review_order'] = analyze(inventory, build_doc,
        dict(status=docs['coverage']['analyzer_status'], complete=docs['coverage']['complete'],
             translation_units=docs['coverage']['translation_units'],
             included_headers=docs['coverage']['included_headers'],
             missing_context=docs['coverage']['missing_context']),
        findings=findings['findings'], graph_edges=graph['edges'])['review_order']
    from .registry import language_family
    return dict(measures=measures, languages=languages, programming_languages=sorted(languages),
                ancillary_languages=[], language_family=language_family(languages), project_key=entry['project_key'],
                analysis_id=entry['analysis_id'], source_tree_sha=entry['source_tree_sha'],
                scope_id=native['scope_id'], domain_id=native['domain_id'], native=native)


def _validate_sequence(admission, reg):
    sequence = admission['revision_sequence']
    if not isinstance(sequence, list) or not sequence:
        raise ValueError('CFamily Git revision sequence required')
    for row in sequence:
        exact(row, ('sha', 'tree', 'timestamp', 'parents'))
        revision(row['sha']); revision(row['tree']); utc(row['timestamp'])
        if not isinstance(row['parents'], list): raise ValueError('CFamily Git parents required')
        for parent in row['parents']: revision(parent)
    if len({r['sha'] for r in sequence}) != len(sequence) or sequence[-1]['sha'] != reg['tip_sha']:
        raise ValueError('CFamily Git tip/sequence mismatch')
    for i, row in enumerate(sequence):
        if (i == 0 and row['parents']) or (i and (not row['parents'] or row['parents'][0] != sequence[i-1]['sha'] or utc(row['timestamp']) < utc(sequence[i-1]['timestamp']))) or utc(row['timestamp']) > utc(reg['ref_observed_utc']):
            raise ValueError('Incomplete/nonchronological CFamily first-parent lineage')
    if admission['git_identity'] != digest(dict(tip=reg['tip_sha'], ref_observed_at=reg['ref_observed_utc'], commits=sequence)):
        raise ValueError('CFamily Git lineage identity mismatch')
    return {r['sha']: i for i, r in enumerate(sequence)}


def validate_admission(admission):
    exact(admission, ('version', 'registration', 'domain', 'entries', 'evidence', 'git_identity', 'revision_sequence'))
    if admission['version'] != ARCHIVE_VERSION: raise ValueError('Unsupported CFamily archive version')
    reg = registration(admission['registration']); domain = _domain(admission['domain'])
    if admission['domain']['scope_policy_sha256'] != digest(reg['scope']):
        raise ValueError('CFamily analyzer scope policy hash mismatch')
    entries, evidence = admission['entries'], admission['evidence']
    if not isinstance(entries, list) or not entries or not isinstance(evidence, list) or len(entries) != len(evidence):
        raise ValueError('Nonempty CFamily entries/evidence required')
    positions = _validate_sequence(admission, reg)
    output, seen, analyses, projects = [], set(), set(), set()
    for entry, proof in zip(entries, evidence):
        record = _entry(entry, reg, admission['domain'], proof)
        pos = positions.get(entry['revision'])
        if pos is None or admission['revision_sequence'][pos]['tree'] != entry['source_tree_sha'] or admission['revision_sequence'][pos]['timestamp'] != entry['state_utc']:
            raise ValueError('CFamily Git revision/tree/state binding mismatch')
        if entry['revision'] in seen or entry['analysis_id'] in analyses:
            raise ValueError('Duplicate CFamily revision/analysis identity')
        projects.add(entry['project_key'])
        if len(projects) > 1: raise ValueError('One CFamily project identity per source required')
        seen.add(entry['revision']); analyses.add(entry['analysis_id'])
        record['native']['lineage_prefix_sha256'] = digest(admission['revision_sequence'][:pos+1])
        output.append(dict(repository_id=reg['repository_id'], revision=entry['revision'], revision_index=pos,
                           observed_utc=entry['state_utc'], domain_id=record['domain_id'], scope_id=record['scope_id'],
                           components={name: record['measures'][key]['value'] for name, key in zip(('maintainability', 'reliability', 'security'), METRICS)},
                           native=record['native']))
    return output


def ingest(index_path, archive, git_path, target):
    if target not in TARGETS: raise ValueError('Explicit supported CFamily target required')
    index = read_json(index_path)
    exact(index, ('version', 'source', 'registration', 'domain', 'horizons', 'entries'))
    if index['version'] != ARCHIVE_VERSION: raise ValueError('Unsupported CFamily archive version')
    provenance(index['source']); reg = registration(index['registration'])
    horizons = index['horizons']
    if (not isinstance(horizons, dict) or not horizons or set(horizons) - set(HORIZONS)
            or any(horizons[k] != HORIZONS[k] or any(type(v) is not int for v in horizons[k]) for k in horizons)):
        raise ValueError('Registered horizon values required')
    lineage = GitArchive(git_path, reg['tip_sha'], reg['ref_observed_utc'])
    evidence = []
    for entry in index['entries']:
        refs = entry.get('artifacts')
        if not isinstance(refs, dict) or set(refs) != set(ROLES): raise ValueError('Complete CFamily artifact references required')
        proof = {role: artifact_path(archive, refs[role]['path']).read_bytes().decode('utf-8') for role in ROLES}
        _entry(entry, reg, index['domain'], proof)
        inventory = json.loads(proof['inventory'])
        tree_entries = [p for p in git(git_path, 'ls-tree', '-r', '-z', '--full-tree', revision(entry['revision'])).split(b'\0') if p]
        paths, git_entries = [], []
        for row in tree_entries:
            info, raw_path = row.split(b'\t', 1); path = raw_path.decode()
            mode, object_type, object_id = info.decode().split()
            if scoped(path, reg['scope']) and (object_type != 'blob' or mode not in ('100644', '100755')):
                raise ValueError('Regular Git CFamily source blobs required; no symlink/submodule source')
            binary = b'\0' in git(git_path, 'cat-file', 'blob', object_id) if object_type == 'blob' else True
            git_entries.append(dict(path=path, mode=mode, object_type=object_type,
                                    git_object_id=object_id, binary=binary))
            paths.append(path)
        if (inventory['git_files'] != sorted(paths) or
                inventory['git_entries'] != git_entries):
            raise ValueError('CFamily archive differs from exact local Git tree inventory')
        evidence.append(proof)
    admission = dict(version=ARCHIVE_VERSION, registration=reg, domain=index['domain'], entries=index['entries'],
                     evidence=evidence, git_identity=lineage.identity,
                     revision_sequence=[dict(c.__dict__, parents=list(c.parents)) for c in lineage.commits])
    rows = validate_admission(admission)
    source = dict(version=SOURCE_VERSION, source=index['source'], target=target, unit=UNIT,
                  horizons=index['horizons'], admission=admission,
                  observations=[dict(row, observation_id=digest(dict(target=target, row=row))) for row in rows])
    derive(source)  # The same projection/clock/target gates must pass before export.
    return source


def validate_source(source):
    exact(source, ('version', 'source', 'target', 'unit', 'horizons', 'admission', 'observations'))
    if source['version'] != SOURCE_VERSION or source['target'] not in TARGETS or source['unit'] != UNIT:
        raise ValueError('Unsupported CFamily observation version/target/unit')
    provenance(source['source'])
    expected = [dict(row, observation_id=digest(dict(target=source['target'], row=row))) for row in validate_admission(source['admission'])]
    if source['observations'] != expected:
        raise ValueError('CFamily observations/evidence/target identity mismatch')
    from prediction.forecasting_mvp import persistence_flow as flow
    if len({r['observed_utc'] for r in expected}) != len(expected):
        raise ValueError('CFamily measured commits sharing a UTC second are blocked')
    projection = dict(version=flow.SOURCE_VERSION, source=source['source'], horizons=source['horizons'],
                      observations=[{k: v for k, v in row.items() if k != 'native'} for row in expected])
    return projection, expected


def derive(source):
    projection, expected = validate_source(source)
    target = source['target']
    from prediction.forecasting_mvp import persistence_flow as flow
    def stock(components):
        flow.total(components)
        return components['maintainability'] if target == 'native_sqale_index_minutes' else flow.total(components)
    history, forecasts = flow.derive(projection, _target=target, _stock=stock)
    by_id = {r['observation_id']: r['native'] for r in expected}
    for row in history: row.update(target=target, unit=UNIT, native=by_id[row['observation_id']])
    for row in forecasts: row.update(unit=UNIT, native=by_id[row['origin_observation_id']])
    return history, forecasts


def metadata(source):
    return dict(source=source['source'], target=source['target'], unit=UNIT,
                evidence='SOFTWARE_VALIDATION_ONLY' if source['source']['kind'] == 'SYNTHETIC' else 'OPERATOR_PROVIDED_UNVALIDATED',
                source_evidence_sha256=digest(source['admission']),
                authenticity='ARCHIVED_ENTITLEMENT_AND_ANALYZER_CLAIMS_BOUND_NOT_INDEPENDENTLY_AUTHENTICATED',
                file_measures='AUTHORITATIVE_SNAPSHOTS_NOT_SUMMED_OR_FORECAST')


def output_outside_sources(output, archive, git_path):
    destination = Path(output).resolve()
    if any(destination.is_relative_to(Path(p).resolve()) for p in (archive, git_path)):
        raise ValueError('CFamily outputs must stay outside immutable archive/Git sources')


def file_risk(native):
    """Return a deliberately non-additive file-risk view."""
    return dict(version='cfamily.file-risk.v1', status='AUTHORITATIVE_SNAPSHOT',
                semantics='PER_FILE_NATIVE_MEASURES_NOT_SUMMED_NOT_PROJECT_FORECAST',
                snapshot_utc=native['snapshot_utc'], project_key=native['project_key'],
                analysis_id=native['analysis_id'], revision=native['revision'],
                source_tree_sha=native['source_tree_sha'],
                files=native['file_measures'])
