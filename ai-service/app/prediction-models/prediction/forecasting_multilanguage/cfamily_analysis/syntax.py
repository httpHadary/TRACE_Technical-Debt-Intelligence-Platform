"""Optional pinned Tree-sitter C/C++ syntax facts; never semantic coverage."""
from importlib import import_module, metadata
from pathlib import PurePosixPath

from contracts import source_path
from .inventory import classify_path

# Optional pins only: nothing is installed or imported until parse_sources().
PINS = {'tree-sitter': '0.25.2', 'tree-sitter-c': '0.24.1', 'tree-sitter-cpp': '0.23.4'}
MAX_INPUT_BYTES = 20_000_000
MAX_FINDINGS = 10_000
MAX_FACTS_PER_FILE = 20_000


def _descendants(node):
    pending = [node]
    while pending:
        current = pending.pop()
        yield current
        pending.extend(reversed(current.children))


def _text(node, data, *, limit=512):
    return data[node.start_byte:node.end_byte].decode('utf-8', errors='replace')[:limit]


def _node_name(node, data):
    name = node.child_by_field_name('name')
    if name is not None:
        return _text(name, data, limit=256)
    declarator = node.child_by_field_name('declarator')
    if declarator is not None:
        for child in _descendants(declarator):
            if child.type in ('identifier', 'field_identifier', 'operator_name', 'destructor_name'):
                return _text(child, data, limit=256)
    return None


def _collect_facts(path, data, root):
    functions, declarations, types, namespaces = [], [], [], []
    includes, directives, candidates, errors, references = [], [], [], [], []
    node_count = 0
    for node in _descendants(root):
        node_count += 1
        line = node.start_point.row + 1
        if node.type in ('ERROR',) or node.is_missing:
            errors.append(dict(file=path, line=line, severity='error',
                               message='Tree-sitter syntax error or missing node'))
            continue
        if node.type == 'function_definition':
            name = _node_name(node, data)
            functions.append(dict(name=name, line=line, end_line=node.end_point.row + 1,
                                  source_range=[node.start_byte, node.end_byte]))
        elif node.type in ('declaration', 'field_declaration', 'parameter_declaration', 'type_definition'):
            declarations.append(dict(kind=node.type, name=_node_name(node, data), line=line,
                                     source=_text(node, data, limit=256)))
        elif node.type in ('class_specifier', 'struct_specifier', 'union_specifier', 'enum_specifier'):
            types.append(dict(kind=node.type.removesuffix('_specifier'), name=_node_name(node, data), line=line))
        elif node.type == 'namespace_definition':
            namespaces.append(dict(name=_node_name(node, data), line=line))
        elif node.type == 'preproc_include':
            target = node.child_by_field_name('path')
            includes.append(dict(target=_text(target, data, limit=512) if target else _text(node, data, limit=512),
                                 line=line, confidence='INFERRED'))
        elif node.type.startswith('preproc_'):
            directives.append(dict(kind=node.type, line=line, text=_text(node, data, limit=256)))
        elif node.type in ('identifier', 'field_identifier', 'type_identifier', 'namespace_identifier'):
            candidates.append(dict(name=_text(node, data, limit=256), line=line,
                                    kind=node.type, resolution='UNKNOWN'))
        if node.type == 'call_expression':
            target = node.child_by_field_name('function')
            if target is not None:
                references.append(dict(name=_text(target, data, limit=256), line=line,
                                       kind='call', resolution='UNKNOWN'))
        elif node.type == 'type_identifier':
            references.append(dict(name=_text(node, data, limit=256), line=line,
                                   kind='type_use', resolution='UNKNOWN'))
        if node_count > MAX_FACTS_PER_FILE:
            raise ValueError('TREE_SITTER_NODE_LIMIT:' + path)
    if len(errors) > MAX_FINDINGS:
        errors = errors[:MAX_FINDINGS]
        errors.append(dict(file=path, line=1, severity='error', message='SYNTAX_FINDING_LIMIT'))
    return dict(file=path, language=classify_path(path)['source_language'],
                symbols=dict(functions=functions, declarations=declarations, types=types,
                             namespaces=namespaces), includes=includes,
                 preprocessor_directives=directives, candidate_references=candidates,
                 references=references,
                metrics=dict(node_count=node_count, function_count=len(functions),
                             declaration_count=len(declarations), type_count=len(types),
                              namespace_count=len(namespaces), include_count=len(includes),
                              reference_occurrence_count=len(references),
                             preprocessor_directive_count=len(directives), parse_error_count=len(errors)),
                failures=[], findings=errors)


def parse_sources(sources, *, header_languages=None):
    """Parse bounded caller-provided source bytes with compatible pinned grammars.

    Ambiguous headers abstain unless caller supplies a context-derived `c` or
    `cpp` language. Candidate identifiers and lexical includes are not resolved
    references or complete dependency evidence.
    """
    result = dict(version='cfamily.treesitter.syntax.v1', mode='SYNTAX_ONLY',
                  status='NOT_TESTED', tool_version=None, findings=[], failures=[],
                  missing_context=[], syntax_facts=[])
    if not isinstance(sources, dict) or not sources or len(sources) > 256:
        raise ValueError('Bounded nonempty source-byte mapping required')
    if header_languages is None:
        header_languages = {}
    if not isinstance(header_languages, dict):
        raise ValueError('Explicit header language context mapping required')
    total = 0
    for path, data in sources.items():
        source_path(path)
        if not isinstance(data, bytes): raise ValueError('Explicit source bytes required')
        total += len(data)
    if total > MAX_INPUT_BYTES: raise ValueError('Tree-sitter source input limit exceeded')
    for path, language in header_languages.items():
        source_path(path)
        if language not in ('c', 'cpp'):
            raise ValueError('Header context must explicitly select c or cpp')
    # Header ambiguity is a missing-context fact even when the optional parser
    # is unavailable.  Do not let an absent dependency erase that inventory
    # limitation from the result.
    result['missing_context'].extend(
        'AMBIGUOUS_HEADER:' + path
        for path, data in sorted(sources.items())
        if classify_path(path)['header_ambiguous'] and path not in header_languages
    )
    try:
        installed = {name: metadata.version(name) for name in PINS}
    except metadata.PackageNotFoundError:
        result['missing_context'].append('OPTIONAL_PINNED_TREE_SITTER_NOT_INSTALLED')
        return result
    result['tool_version'] = ';'.join(k + '=' + v for k, v in sorted(installed.items()))
    if installed != PINS:
        result.update(status='FAILED', failures=['TREE_SITTER_PIN_MISMATCH'])
        return result
    try:
        ts = import_module('tree_sitter')
        parsers = {lang: ts.Parser(ts.Language(import_module('tree_sitter_' + lang).language()))
                   for lang in ('c', 'cpp')}
        for path, data in sorted(sources.items()):
            facts = classify_path(path)
            lang = header_languages.get(path) if facts['header_ambiguous'] else facts['source_language']
            if facts['header_ambiguous'] and lang is None:
                continue
            if lang not in parsers:
                result['missing_context'].append('UNSUPPORTED_SYNTAX_FILE:' + path)
                continue
            if b'\0' in data:
                result['failures'].append('BINARY_SOURCE:' + path)
                continue
            root = parsers[lang].parse(data).root_node
            record = _collect_facts(path, data, root)
            record['language'] = lang
            result['syntax_facts'].append(record)
            result['findings'].extend(record['findings'])
            if len(result['findings']) > MAX_FINDINGS:
                result['findings'] = result['findings'][:MAX_FINDINGS]
                result['failures'].append('SYNTAX_FINDING_LIMIT')
                break
    except (ImportError, AttributeError, TypeError, ValueError) as exc:
        result['failures'].append('TREE_SITTER_FAILURE:' + type(exc).__name__)
    result['status'] = ('FAILED' if result['failures'] else
                        'PARTIAL' if result['missing_context'] else 'SUCCESS')
    return result


def standalone_analysis(sources, *, repository_id='standalone', header_languages=None, cppcheck_executable=None,
                        cppcheck_version=None, timeout=20, max_bytes=2_000_000):
    """Analyze uploaded files without requiring Sonar or a project build context."""
    from .analysis import _cppcheck, _include_edges
    from .inventory import build_inventory
    from .source import lexical_facts
    if not isinstance(sources, dict) or not sources:
        raise ValueError('Nonempty standalone source mapping required')
    inventory = build_inventory(sorted(sources), repository_id=repository_id, content=sources)
    lexical = lexical_facts(sources)
    syntax = parse_sources(sources, header_languages=header_languages)
    checked = dict(status='NOT_TESTED', findings=[], failures=[], version=None)
    if cppcheck_executable:
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory(prefix='td360-cfamily-') as temp:
            root = Path(temp)
            for path, data in sources.items():
                destination = root / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
            source_paths = [p for p in sources if classify_path(p)['source_kind'] in ('C_SOURCE', 'CPP_SOURCE')]
            if not source_paths:
                checked = dict(status='BLOCKED', findings=[], failures=['NO_UNAMBIGUOUS_TRANSLATION_UNIT'], version=None)
            else:
                checked = _cppcheck(cppcheck_executable, source_paths, cwd=root,
                                    expected_version=cppcheck_version, timeout=timeout,
                                    max_bytes=max_bytes)
    facts_by_path = {row['file']: row for row in syntax['syntax_facts']}
    findings = [dict(row, rule='SYNTAX_ERROR', tool='tree-sitter', tool_version=syntax['tool_version'])
                for row in syntax['findings']] + [dict(row, tool_version=checked['version']) for row in checked['findings']]
    reference_counts = {}
    for row in syntax['syntax_facts']:
        references = row.get('references', ())
        reference_counts[row['file']] = dict(
            total=len(references),
            by_kind={kind: sum(ref['kind'] == kind for ref in references)
                     for kind in sorted({ref['kind'] for ref in references})})
    graph_edges = _include_edges(lexical, {row['path'] for row in inventory['entries']})
    return dict(version='cfamily.preliminary.v1', analysis_tier='STANDALONE_SYNTAX_AND_OPTIONAL_SOURCE_ANALYSIS',
                status='PARTIAL' if syntax['status'] != 'SUCCESS' or checked['status'] not in ('SUCCESS', 'NOT_TESTED') else 'AVAILABLE',
                inventory=inventory, syntax=dict(status=syntax['status'], tool_version=syntax['tool_version'],
                    facts=syntax['syntax_facts'], findings=syntax['findings'], failures=syntax['failures']),
                 analyzer=dict(name='cppcheck', status=checked['status'], version=checked['version'],
                               findings=checked['findings'], failures=checked['failures'],
                               diagnostics=checked.get('diagnostics', [])),
                 findings=findings,
                 reference_counts=reference_counts,
                source_metrics={path: {'lexical': next(row['metrics'] for row in lexical['files'] if row['file'] == path),
                                       'tree_sitter': facts_by_path[path]['metrics'] if path in facts_by_path else None}
                                for path in sorted(sources)},
                lexical_facts=lexical,
                coverage=dict(expected_files=len(sources), parsed_files=len(facts_by_path),
                    status='PARTIAL' if syntax['status'] != 'SUCCESS' else 'SYNTAX_ONLY',
                    missing_context=sorted(set(syntax['missing_context']) |
                        {'COMPILATION_FLAGS_UNAVAILABLE', 'MACROS_AND_INCLUDE_PATHS_UNVERIFIED',
                         'SEMANTIC_REFERENCES_UNRESOLVED', 'NATIVE_SONAR_MEASUREMENTS_UNAVAILABLE'})),
                 graph=dict(status='PARTIAL', edges=graph_edges,
                     semantic_completeness='LEXICAL_INCLUDE_CANDIDATES_ONLY'),
                 debt=dict(status='UNAVAILABLE', native_measurements=None, estimated_minutes=None),
                 native_execution=dict(status='BLOCKED_LICENSE', reason='ENTITLED_SONAR_SERVER_NOT_CONFIGURED'),
                forecast=dict(status='INELIGIBLE', eligible=False, reason='COMPLETE_NATIVE_MEASUREMENTS_REQUIRED'))
