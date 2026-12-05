"""Fail-closed orchestration for optional CFamily analysis evidence."""
import importlib.util
import json
import os
import math
import resource
import signal
import selectors
import shutil
import subprocess
import posixpath
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
import time

from prediction.forecasting_multilanguage.contracts import digest
from .graph import dependency_graph
from .inventory import reconcile_scope


def _include_edges(lexical, inventory_paths):
    """Turn lexical include candidates into path-bound or unresolved edges."""
    edges = []
    for row in lexical.get('files', ()):
        for include in row.get('includes', ()):
            target = include['target'].strip('"<>')
            candidates = {target, posixpath.normpath(posixpath.join(posixpath.dirname(row['file']), target))}
            resolved = sorted(candidate for candidate in candidates if candidate in inventory_paths)
            edges.append(dict(source=row['file'], target=resolved[0] if len(resolved) == 1 else target,
                              kind='include', confidence='RESOLVED' if len(resolved) == 1 else 'UNRESOLVED',
                              directed=True))
    return edges


def tool_status():
    from .syntax import PINS
    try:
        installed = {name: __import__('importlib.metadata', fromlist=['version']).version(name)
                     for name in PINS}
        syntax_status = 'AVAILABLE' if installed == PINS else 'BLOCKED_PIN_MISMATCH'
    except Exception:
        syntax_status = 'NOT_TESTED'
    return {
        'tree_sitter': syntax_status,
        'cppcheck': 'AVAILABLE' if shutil.which('cppcheck') else 'NOT_TESTED',
        'clangd': 'AVAILABLE' if shutil.which('clangd') else 'NOT_TESTED',
        'glean': 'AVAILABLE' if shutil.which('glean') else 'NOT_TESTED',
    }


def _run_bounded(command, *, cwd, timeout, max_bytes):
    """Capture bounded subprocess output, terminating on time/size limits."""
    if not isinstance(timeout, (int, float)) or not 0 < timeout <= 20:
        raise ValueError('Tool timeout must be in (0, 20] seconds')
    if type(max_bytes) is not int or not 0 < max_bytes <= 2_000_000:
        raise ValueError('Tool output limit must be in (0, 2 MB]')
    def limit_resources():
        cpu_seconds = max(1, math.ceil(timeout))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
        resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, shell=False, close_fds=True,
                               start_new_session=True, preexec_fn=limit_resources)
    selector = selectors.DefaultSelector()
    stdout_fd, stderr_fd = process.stdout.fileno(), process.stderr.fileno()
    buffers = {stdout_fd: bytearray(), stderr_fd: bytearray()}
    selector.register(process.stdout, selectors.EVENT_READ)
    selector.register(process.stderr, selectors.EVENT_READ)
    deadline = time.monotonic() + timeout
    total = 0
    failure = None
    try:
        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                failure = 'TIMEOUT'
                os.killpg(process.pid, signal.SIGKILL)
                break
            for key, _ in selector.select(min(remaining, .25)):
                chunk = os.read(key.fd, min(65536, max_bytes - total + 1))
                if not chunk:
                    selector.unregister(key.fileobj)
                    key.fileobj.close()
                    continue
                total += len(chunk)
                if total > max_bytes:
                    failure = 'OUTPUT_LIMIT'
                    os.killpg(process.pid, signal.SIGKILL)
                    break
                buffers[key.fd].extend(chunk)
            if failure:
                break
        if failure:
            for file in (process.stdout, process.stderr):
                if not file.closed:
                    selector.unregister(file)
                    file.close()
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL); process.wait()
    finally:
        selector.close()
        for file in (process.stdout, process.stderr):
            if not file.closed:
                file.close()
    return process.returncode, bytes(buffers[stdout_fd]), bytes(buffers[stderr_fd]), failure


def _cppcheck(executable, paths=(), *, cwd=None, expected_version=None,
              timeout=20, max_bytes=2_000_000, build_evidence=None,
              include_paths=(), defines=(), platform=None):
    """Run explicitly requested Cppcheck only; return machine evidence/failure."""
    if not executable:
        return dict(status='NOT_TESTED', findings=[], diagnostics=[], failures=[], version=None)
    if not expected_version:
        return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['EXPLICIT_VERSION_PIN_REQUIRED'], version=None)
    if not cwd or not isinstance(paths, (list, tuple)) or len(paths) > 256:
        return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['BOUNDED_LOCAL_FILE_LIST_REQUIRED'], version=None)
    root = Path(cwd).resolve()
    normalized = []
    total_size = 0
    compile_database = None
    if build_evidence is not None:
        try:
            from .compile_db import validate_build_evidence
            validated = validate_build_evidence(build_evidence)
            if validated['mode'] != 'COMPILATION_DATABASE':
                return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['CPPCHECK_REQUIRES_COMPILATION_DATABASE'], version=None)
            compile_database = validated['compile_database']
            if Path(compile_database['repository_root']).resolve() != root:
                return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['COMPILE_DATABASE_ROOT_MISMATCH'], version=None)
            paths = tuple(sorted(set(paths) | set(compile_database['translation_units'])))
        except (ValueError, KeyError, TypeError, OSError) as exc:
            return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['INVALID_COMPILE_DATABASE:' + type(exc).__name__], version=None)
    if not paths and compile_database is None:
        return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['BOUNDED_LOCAL_FILE_LIST_REQUIRED'], version=None)
    if len(paths) > 256:
        return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['SOURCE_FILE_COUNT_LIMIT'], version=None)
    for item in paths:
        if not isinstance(item, str) or not item or '\0' in item or len(item) > 1024:
            return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['INVALID_TOOL_PATH'], version=None)
        path = Path(item)
        if not path.is_absolute(): path = root / path
        resolved = path.resolve()
        if not resolved.is_relative_to(root) or path.is_symlink() or not resolved.is_file():
            return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['TOOL_PATH_OUTSIDE_ROOT_OR_NOT_FILE'], version=None)
        total_size += resolved.stat().st_size
        if total_size > 20_000_000:
            return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['SOURCE_INPUT_LIMIT'], version=None)
        normalized.append(resolved.relative_to(root).as_posix())
    if (len(include_paths) > 128 or len(defines) > 512 or
            any(not isinstance(value, str) or not value or '\0' in value or len(value) > 2048
                for value in list(include_paths) + list(defines))):
        return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['INVALID_ANALYSIS_OPTIONS'], version=None)
    if platform is not None and (not isinstance(platform, str) or not platform or '\0' in platform or len(platform) > 128):
        return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['INVALID_PLATFORM_OPTION'], version=None)
    try:
        version_code, version_out, version_err, failure = _run_bounded(
            [executable, '--version'], cwd=root, timeout=5, max_bytes=4096)
    except OSError as exc:
        return dict(status='FAILED', findings=[], diagnostics=[], failures=[type(exc).__name__], version=None)
    version = (version_out + version_err).decode(errors='replace').strip()
    if failure or version_code != 0 or expected_version != version:
        return dict(status='BLOCKED', findings=[], diagnostics=[], failures=['CPPCHECK_VERSION_PIN_MISMATCH'], version=version[:512])
    try:
        project_file = None
        temp_context = tempfile.TemporaryDirectory(prefix='td360-cppcheck-') if compile_database else None
        if compile_database:
            project_file = Path(temp_context.name) / 'compile_commands.json'
            # Cppcheck resolves a relative compile-command directory relative
            # to the database file, not the analysis cwd.  Preserve the
            # validated command content while materializing only its directory
            # anchors as absolute paths in the temporary tool input.
            project_rows = json.loads(compile_database['database_raw'])
            for row in project_rows:
                directory = Path(row.get('directory', '.'))
                if not directory.is_absolute():
                    directory = root / directory
                row['directory'] = str(directory.resolve())
            project_file.write_text(json.dumps(project_rows, separators=(',', ':')), encoding='utf-8')
        command = [executable, '--xml', '--xml-version=2', '--enable=all']
        if project_file is not None:
            command.append('--project=' + str(project_file))
        command.extend(['-I' + value for value in include_paths])
        command.extend(['-D' + value for value in defines])
        if platform:
            command.append('--platform=' + platform)
        if project_file is None:
            command.extend(normalized)
        returncode, stdout, stderr, failure = _run_bounded(command, cwd=root,
            timeout=timeout, max_bytes=max_bytes)
        if temp_context:
            temp_context.cleanup()
    except (OSError, ValueError) as exc:
        return dict(status='FAILED', findings=[], diagnostics=[], failures=[type(exc).__name__], version=None)
    if failure:
        return dict(status='FAILED', findings=[], diagnostics=[], failures=[failure], version=version[:512])
    findings, diagnostics = [], []
    try:
        xml = ET.fromstring(stderr or b'<results/>')
        for error in xml.findall('.//error'):
            location = error.find('location')
            raw_file = location.get('file') if location is not None else None
            if raw_file:
                raw_path = Path(raw_file)
                if not raw_path.is_absolute(): raw_path = root / raw_path
                resolved = raw_path.resolve()
                if not resolved.is_relative_to(root):
                    return dict(status='FAILED', findings=[], diagnostics=[], failures=['FINDING_OUTSIDE_ROOT'], version=version[:512])
                raw_file = resolved.relative_to(root).as_posix()
            record = dict(rule=error.get('id'), severity=error.get('severity'),
                                  message=error.get('msg'), file=raw_file,
                                  line=int(location.get('line')) if location is not None and location.get('line', '').isdigit() else None,
                                  tool='cppcheck')
            (findings if raw_file else diagnostics).append(record)
    except ET.ParseError:
        return dict(status='FAILED', findings=[], diagnostics=[], failures=['INVALID_CPPCHECK_XML'], version=None)
    return dict(status='SUCCESS' if returncode == 0 else 'FAILED', findings=findings,
                diagnostics=diagnostics,
                failures=[] if returncode == 0 else [f'EXIT_{returncode}'], version=version[:512])


def _syntax_evidence(value, inventory_paths):
    if value is None:
        return dict(status='NOT_TESTED', tool_version=None, findings=[], failures=[], missing_context=[], syntax_facts=[])
    required = {'version', 'status', 'tool_version', 'findings', 'failures', 'missing_context', 'mode', 'syntax_facts'}
    if not isinstance(value, dict) or set(value) != required or value['version'] != 'cfamily.treesitter.syntax.v1':
        raise ValueError('Versioned Tree-sitter syntax evidence required')
    if value['mode'] != 'SYNTAX_ONLY' or value['status'] not in ('SUCCESS', 'FAILED', 'PARTIAL', 'NOT_TESTED'):
        raise ValueError('Tree-sitter may provide syntax-only evidence')
    if any(not isinstance(value[k], list) for k in ('findings', 'failures', 'missing_context', 'syntax_facts')):
        raise ValueError('Tree-sitter findings/failure/context lists required')
    for row in value['findings']:
        if (not isinstance(row, dict) or set(row) != {'file', 'line', 'message', 'severity'}
                or row['file'] not in inventory_paths or row['severity'] not in ('error', 'warning')
                or type(row['line']) is not int or row['line'] < 1
                or not isinstance(row['message'], str)):
            raise ValueError('Invalid Tree-sitter syntax finding')
    syntax_facts = []
    for row in value['syntax_facts']:
        if (not isinstance(row, dict) or row.get('file') not in inventory_paths
                or not isinstance(row.get('metrics'), dict)
                or any(type(metric) is not int or metric < 0 for metric in row['metrics'].values())):
            raise ValueError('Invalid syntax-derived source facts')
        syntax_facts.append(row)
    return dict(status=value['status'], tool_version=value['tool_version'],
                findings=[dict(r, rule='SYNTAX_ERROR', tool='tree-sitter', tool_version=value['tool_version'])
                          for r in value['findings']],
                failures=value['failures'], missing_context=value['missing_context'],
                syntax_facts=syntax_facts)


def analyze(inventory, build_evidence, analyzer_coverage, *, findings=(), graph_edges=(),
            cache=None, tool_executable=None, tool_version=None, tool_paths=(), tool_cwd=None,
            tree_sitter_evidence=None, syntax_sources=None, header_languages=None,
             cppcheck_include_paths=(), cppcheck_defines=(), cppcheck_platform=None,
             changed_paths=(), context_changes=(), historical_changes=()):
    """Produce explicit analysis, missingness and graph evidence.

    The caller supplies analyzer coverage.  This function never treats a suffix
    or a successful lexical parse as proof of compilation/header inclusion.
    """
    coverage = reconcile_scope(inventory, build_evidence, analyzer_coverage)
    checked = _cppcheck(tool_executable, tool_paths, cwd=tool_cwd,
                        expected_version=tool_version, build_evidence=build_evidence,
                        include_paths=cppcheck_include_paths, defines=cppcheck_defines,
                        platform=cppcheck_platform) if tool_executable else dict(status='NOT_TESTED', findings=[], failures=[], version=None)
    header_resolution = None
    lexical = None
    if tree_sitter_evidence is None and syntax_sources is not None:
        from .syntax import parse_sources
        from .source import lexical_facts
        selected_languages = dict(header_languages or {})
        lexical = lexical_facts(syntax_sources)
        source_texts = {path: value.decode('utf-8', errors='replace')
                        for path, value in syntax_sources.items()}
        if build_evidence.get('mode') == 'COMPILATION_DATABASE':
            from .inventory import resolve_header_languages
            header_resolution = resolve_header_languages(inventory, source_texts,
                                                          build_evidence['compile_database'])
            for path, row in header_resolution['headers'].items():
                if row['source_language'] is not None:
                    selected_languages.setdefault(path, row['source_language'])
        tree_sitter_evidence = parse_sources(syntax_sources, header_languages=selected_languages)
    syntax = _syntax_evidence(tree_sitter_evidence, {r['path'] for r in inventory['entries']})
    analyzed_paths = {r['path'] for r in coverage['files']
                      if r['status'] in ('ANALYZED_TRANSLATION_UNIT', 'INCLUDED_HEADER')}
    supplied_findings = []
    for row in list(findings) + checked['findings'] + syntax['findings']:
        if (not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in ('rule', 'severity', 'file'))
                or row['file'] not in analyzed_paths):
            raise ValueError('Findings require rule, severity and file')
        supplied_findings.append(dict(row, tool=row.get('tool', 'ARCHIVED_ANALYZER'),
                                      tool_version=row.get('tool_version', row.get('version', checked['version']))))
    syntax_facts = syntax['syntax_facts']
    edges = list(graph_edges)
    inventory_paths = {row['path'] for row in inventory['entries']}
    if build_evidence.get('mode') == 'COMPILATION_DATABASE' and syntax_sources is not None:
        if header_resolution is None:
            from .inventory import resolve_header_languages
            source_texts = {path: value.decode('utf-8', errors='replace')
                            for path, value in syntax_sources.items()}
            header_resolution = resolve_header_languages(inventory, source_texts,
                                                          build_evidence['compile_database'])
        edges.extend(header_resolution['include_candidates'])
    if lexical:
        edges.extend(_include_edges(lexical, inventory_paths))
    for row in syntax_facts:
        for include in row['includes']:
            target = include['target'].strip('"<>')
            candidates = {target, posixpath.normpath(posixpath.join(posixpath.dirname(row['file']), target))}
            resolved = sorted(candidate for candidate in candidates if candidate in inventory_paths)
            edges.append(dict(source=row['file'], target=resolved[0] if len(resolved) == 1 else target,
                              kind='include', confidence='RESOLVED' if len(resolved) == 1 else 'UNRESOLVED',
                              directed=True))
    graph = dependency_graph(edges=edges, nodes=[r['path'] for r in inventory['entries']],
                             cochange=historical_changes)
    widened = bool(context_changes) or any(p.endswith(
        ('.h', '.hh', '.hpp', '.hxx', '.h++', '.ipp', '.tpp', '.inl'))
        for p in changed_paths)
    from .graph import reverse_impact
    changed = sorted(set(changed_paths))
    graph_changed = sorted(set(changed) & set(graph['nodes']))
    widened = widened or len(graph_changed) != len(changed)
    impact = reverse_impact(graph, changed, widen=widened) if changed else dict(
        version='cfamily.impact.v2', status='EMPTY', changed=[], impacted=[],
        confidence='NO_GRAPH_CHANGE_EVIDENCE')
    missing = dict(required_scope=coverage['missing_required'],
                   outside_analyzer_scope=coverage['outside_analyzer_scope'],
                   missing_context=sorted(set(coverage['missing_context']) | set(context_changes) | set(syntax['missing_context'])),
                   header_inclusion_not_reported=sorted(r['path'] for r in coverage['files']
                                                        if r['reason'] == 'HEADER_NOT_REPORTED_INCLUDED'))
    priorities = {path: 4 for path in graph['nodes']}
    reasons = {path: ['REMAINING_INVENTORY'] for path in graph['nodes']}
    for path in coverage['missing_required']:
        priorities[path] = 0; reasons[path] = ['MISSING_REQUIRED_SCOPE']
    for row in supplied_findings:
        path = row['file']
        severity = str(row['severity']).lower()
        level = 1 if severity == 'error' else 2 if severity in ('warning', 'performance') else 3
        priorities[path] = min(priorities.get(path, 4), level)
        reasons.setdefault(path, []).append('ANALYZER_FINDING:' + severity)
    for path in changed:
        if path in priorities:
            priorities[path] = min(priorities[path], 2); reasons[path].append('CHANGED_CONTEXT')
    for path in impact['impacted']:
        if path in priorities:
            priorities[path] = min(priorities[path], 3); reasons[path].append('DEPENDENCY_IMPACT')
    review_paths = sorted(priorities, key=lambda p: (priorities[p], p))
    reference_counts = {}
    for row in syntax_facts:
        references = row.get('references', ())
        reference_counts[row['file']] = dict(
            total=len(references),
            by_kind={kind: sum(ref['kind'] == kind for ref in references)
                     for kind in sorted({ref['kind'] for ref in references})})
    return {
        'version': 'cfamily.analysis.v2',
        'status': 'COMPLETE' if coverage['complete'] and not checked['failures'] and not syntax['failures'] else 'BLOCKED',
        'coverage': coverage,
        'findings': supplied_findings,
        'tool_diagnostics': checked.get('diagnostics', []),
        'syntax_facts': syntax_facts,
        'lexical_facts': lexical,
        'header_resolution': header_resolution,
        'unresolved_references': [dict(file=row['file'], name=ref['name'], line=ref['line'],
                                       kind=ref['kind'], status='UNKNOWN')
                                  for row in syntax_facts for ref in row.get('references', row['candidate_references'])],
        'reference_counts': reference_counts,
        'source_metrics': ({row['file']: dict(lexical=row['metrics'],
                                              tree_sitter=next((fact['metrics'] for fact in syntax_facts
                                                               if fact['file'] == row['file']), None))
                            for row in lexical['files']} if lexical else
                           {row['file']: row['metrics'] for row in syntax_facts}),
        'findings_status': checked['status'],
        'findings_failures': checked['failures'],
        'tool_versions': dict(tool_status(), cppcheck_run=checked['version'], tree_sitter_evidence=syntax['tool_version']),
        'graph': graph,
        'review_order': dict(version='cfamily.review-order.v1', method='NON_PROBABILISTIC',
                             order=[dict(path=p, priority=priorities[p], reasons=sorted(set(reasons[p])))
                                    for p in review_paths],
                             changed_paths=changed,
                             widened=widened,
                             impact=impact,
                             evidence='COLD_START_EVIDENCE_ONLY_NOT_PROBABILITY_OR_HISTORY'),
        'missingness': missing,
        'cache': {'status': 'NOT_USED' if cache is None else 'SUPPLIED_BY_CALLER',
                  'file_measures_excluded_from_project_debt': True},
        'analysis_sha256': digest(dict(coverage=coverage, findings=supplied_findings,
                                       graph=graph, missingness=missing)),
    }
