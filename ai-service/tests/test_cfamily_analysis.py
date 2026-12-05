"""Synthetic CFamily inventory/analysis contracts; no builds or scans."""
import json
import os
import subprocess

import pytest

from prediction.forecasting_multilanguage.cfamily_analysis import (
    CFamilyAnalysisCache, analyze, build_inventory, cache_key, dependency_graph,
    read_compile_database, reconcile_scope, reverse_impact,
)
from prediction.forecasting_multilanguage.cfamily_analysis.context import read_context
from prediction.forecasting_multilanguage.cfamily_analysis.syntax import parse_sources
from prediction.forecasting_multilanguage.contracts import digest


def build_evidence(units=('src/main.cpp',)):
    database = read_compile_database([dict(directory='/synthetic', file=p,
        arguments=['c++', '-c', p]) for p in units], repository_root='/synthetic')
    return dict(version='cfamily.build.evidence.v2', mode='COMPILATION_DATABASE',
                compile_database=database)


def test_cfamily_inventory_keeps_c_cpp_shared_and_headers_ambiguous():
    inventory = build_inventory(['src/main.c', 'src/main.cpp', 'src/api.h', 'src/template.hpp', 'notes.md'],
                                repository_id='mixed', roots=['src'])
    rows = {r['path']: r for r in inventory['entries']}
    assert rows['src/main.c']['source_kind'] == 'C_SOURCE'
    assert rows['src/main.cpp']['source_kind'] == 'CPP_SOURCE'
    assert rows['src/main.c']['analyzer_language'] == rows['src/main.cpp']['analyzer_language'] == 'cpp'
    assert rows['src/api.h']['header_ambiguous'] is True
    assert rows['src/api.h']['source_language'] is None
    assert rows['notes.md']['inventory_status'] == 'OUTSIDE_ANALYZER_SCOPE'


def test_inventory_recognizes_required_cfamily_suffixes_without_resolving_headers():
    from prediction.forecasting_multilanguage.cfamily_analysis.inventory import CFAMILY_SUFFIXES, classify_path
    required = {'.c', '.h', '.cpp', '.cc', '.cxx', '.c++', '.hpp', '.hh', '.hxx',
                '.h++', '.ipp', '.tpp', '.inl'}
    assert required <= CFAMILY_SUFFIXES
    for suffix in required:
        row = classify_path('src/example' + suffix)
        assert row['analyzer_language'] == 'cpp'
        if suffix in {'.h', '.hpp', '.hh', '.hxx', '.h++', '.ipp', '.tpp', '.inl'}:
            assert row['header_ambiguous'] is True
            assert row['source_language'] is None


@pytest.mark.parametrize('bad', [
    [{'directory': '.', 'file': '../outside.cpp', 'arguments': ['c++', '-c', 'x.cpp']}],
    [{'directory': '.', 'file': 'x.cpp', 'command': 'c++ "unterminated'}],
    [{'directory': '.', 'file': 'x.cpp'}],
])
def test_compile_database_rejects_unsafe_or_incomplete_rows(tmp_path, bad):
    with pytest.raises(ValueError):
        read_compile_database(bad, repository_root=tmp_path)


def test_compile_database_records_commands_without_executing_them(tmp_path):
    source = tmp_path/'src'; source.mkdir()
    (source/'main.cpp').write_text('int main() {}\n')
    record = read_compile_database([dict(directory=str(tmp_path), file='src/main.cpp',
        arguments=['clang++', '-I', 'include', '-D', 'FEATURE=1', '-std=c++20', '-c', 'src/main.cpp'])],
        repository_root=tmp_path)
    assert record['complete'] is True
    assert record['translation_units'] == ['src/main.cpp']
    assert record['commands'][0]['includes'] == ['include']
    assert record['commands'][0]['defines'] == ['FEATURE=1']
    assert record['commands'][0]['flags'] == ['-std=c++20', 'clang++', 'src/main.cpp']


def test_compile_database_keeps_multiple_configurations_and_external_include_context(tmp_path):
    rows = [dict(directory=str(tmp_path), file='src/a.cpp', arguments=['c++', '-c', 'src/a.cpp']),
            dict(directory=str(tmp_path), file='src/a.cpp', arguments=['clang++', '-DDEBUG=1', '-c', 'src/a.cpp'])]
    parsed_variants = read_compile_database(rows, repository_root=tmp_path)
    assert parsed_variants['translation_units'] == ['src/a.cpp']
    assert len(parsed_variants['commands']) == 2
    assert len({command['command_sha256'] for command in parsed_variants['commands']}) == 2
    rows[0]['arguments'] = ['c++', '-I', '/outside', '-c', 'src/a.cpp']
    parsed = read_compile_database(rows[:1], repository_root=tmp_path)
    assert parsed['commands'][0]['includes'] == ['external:/outside']


def test_header_resolution_uses_compilation_includers_and_search_paths(tmp_path):
    inventory = build_inventory(['src/a.cpp', 'include/api.h'], roots=['src', 'include'])
    database = read_compile_database([dict(directory=str(tmp_path), file='src/a.cpp',
        arguments=['clang++', '-I', 'include', '-std=c++20', '-c', 'src/a.cpp'])], repository_root=tmp_path)
    from prediction.forecasting_multilanguage.cfamily_analysis.inventory import resolve_header_languages
    result = resolve_header_languages(inventory, {'src/a.cpp': '#include "api.h"\n'}, database)
    assert result['headers']['include/api.h']['source_language'] == 'cpp'
    assert result['headers']['include/api.h']['status'] == 'INFERRED_SINGLE_TU_CONTEXT'
    assert result['semantic_resolution'] == 'NOT_CLAIMED'


def test_coverage_requires_explicit_included_header_and_complete_tus():
    inventory = build_inventory(['src/a.cpp', 'src/api.hpp', 'src/unused.c'], roots=['src'])
    build = build_evidence(['src/a.cpp'])
    complete = reconcile_scope(inventory, build,
        dict(status='SUCCESS', complete=True, translation_units=['src/a.cpp'],
             included_headers=['src/api.hpp'], missing_context=[]))
    assert complete['status'] == 'COMPLETE'
    files = {r['path']: r['status'] for r in complete['files']}
    assert files == {'src/a.cpp': 'ANALYZED_TRANSLATION_UNIT',
                     'src/api.hpp': 'INCLUDED_HEADER',
                     'src/unused.c': 'OUTSIDE_ANALYZER_SCOPE'}
    without_header = reconcile_scope(inventory, build,
        dict(status='SUCCESS', complete=True, translation_units=['src/a.cpp'],
             included_headers=[], missing_context=[]))
    assert without_header['status'] == 'COMPLETE'
    assert without_header['files'][1]['reason'] == 'HEADER_NOT_REPORTED_INCLUDED'
    missing_tu = reconcile_scope(inventory, build,
        dict(status='SUCCESS', complete=True, translation_units=[],
             included_headers=[], missing_context=['compile command absent']))
    assert missing_tu['status'] == 'BLOCKED'
    assert missing_tu['missing_required'] == ['src/a.cpp']
    failed = reconcile_scope(inventory, build, dict(status='FAILED', complete=False,
        translation_units=[], included_headers=[], missing_context=[]))
    assert failed['status'] == 'BLOCKED' and failed['analyzer_status'] == 'FAILED'


def test_auto_config_scope_is_distinct_and_hash_bound():
    inventory = build_inventory(['src/a.c', 'include/a.h', 'docs/readme.md'], roots=['src', 'include'])
    auto = dict(version='cfamily.build.evidence.v2', mode='AUTOCONFIG',
                config_evidence='fixture config', result_evidence='fixture result',
                config_hash=__import__('hashlib').sha256(b'fixture config').hexdigest(),
                result_hash=__import__('hashlib').sha256(b'fixture result').hexdigest(),
                config_status='SUCCESS', result_status='SUCCESS')
    coverage = reconcile_scope(inventory, auto,
        dict(status='SUCCESS', complete=True, translation_units=['src/a.c'],
             included_headers=['include/a.h'], missing_context=[]))
    assert coverage['status'] == 'COMPLETE'
    assert coverage['required_translation_units'] == ['src/a.c']
    with pytest.raises(ValueError, match='Hash-bound'):
        reconcile_scope(inventory, {**auto, 'result_hash': None},
            dict(status='SUCCESS', complete=True, translation_units=['src/a.c'],
                 included_headers=[], missing_context=[]))


def test_graph_reverse_impact_and_context_widening_are_not_probabilities():
    graph = dependency_graph(nodes=['a.cpp', 'b.h', 'c.cpp'], edges=[
        dict(source='a.cpp', target='b.h', confidence='INFERRED'),
        dict(source='c.cpp', target='a.cpp', confidence='UNKNOWN')])
    impact = reverse_impact(graph, ['b.h'])
    assert impact['impacted'] == ['a.cpp', 'b.h', 'c.cpp']
    assert impact['confidence'] == 'UNKNOWN'
    broad = reverse_impact(graph, ['b.h'], widen=True)
    assert broad['status'] == 'WIDENED'
    assert 'probability' not in str(broad).lower()
    absent = reverse_impact(graph, ['new-file.cpp'], widen=True)
    assert absent['status'] == 'WIDENED'
    assert absent['changed'] == ['new-file.cpp']
    with pytest.raises(ValueError, match='missing'):
        reverse_impact(graph, ['new-file.cpp'])


def test_graph_preserves_directed_relationships_reference_weights_and_historical_cochange():
    graph = dependency_graph(nodes=['a.cpp', 'b.h', 'c.cpp'], edges=[
        dict(source='a.cpp', target='b.h', kind='include', confidence='RESOLVED'),
        dict(source='a.cpp', target='b.h', kind='include', confidence='RESOLVED'),
    ], cochange=[['a.cpp', 'c.cpp'], ['a.cpp', 'c.cpp']])
    directed = next(row for row in graph['edges'] if row['kind'] == 'include')
    cochange = next(row for row in graph['edges'] if row['kind'] == 'cochange')
    assert directed['directed'] is True and directed['weight'] == 2
    assert cochange['directed'] is False and cochange['weight'] == 2
    assert graph['historical'] == {'status': 'SUPPLIED', 'cochange_events': 2,
                                   'cochange_relationships': 2}
    assert graph['relationship_counts']['include'] == 1


def test_cache_abstains_without_fresh_parity_and_on_changed_context(tmp_path):
    key = cache_key(repository_id='repo', revision='a'*40, source_tree_sha='b'*40,
                    source_scope=['src'], tools={'cppcheck': 'NOT_TESTED'}, rules='c'*64,
                    commands=['cmd1'], includes=['inc'], macros=['X=1'], lookups=['x.h'])
    with CFamilyAnalysisCache(tmp_path/'cache.db') as cache:
        cache.put(key, {'findings': []}, source_fingerprint='source-1')
        assert cache.get(key, source_fingerprint='source-1')['status'] == 'ABSTAIN'
        parity = cache.record_fresh_parity(key, {'findings': []}, source_fingerprint='source-1',
                  elapsed_ms=2.0, cpu_ms=1.0, ram_bytes=4096, avoided_work=1)
        assert parity['status'] == 'PASS'
        assert cache.get(key, source_fingerprint='source-1')['status'] == 'HIT'
        assert cache.get(key, source_fingerprint='source-2')['status'] == 'ABSTAIN'
        assert cache.stats()['parity_pass'] == 1
        assert cache.record_fresh_parity(key, {'findings': ['new']},
            source_fingerprint='source-1')['status'] == 'FAIL'
        assert cache.get(key, source_fingerprint='source-1')['status'] == 'ABSTAIN'
    changed = cache_key(repository_id='repo', revision='a'*40, source_tree_sha='b'*40,
                        source_scope=['src'], tools={'cppcheck': 'NOT_TESTED'}, rules='c'*64,
                        commands=['cmd2'], includes=['inc'], macros=['X=1'], lookups=['x.h'])
    assert changed != key


def test_static_context_capture_does_not_run_build_data(tmp_path):
    cmake = tmp_path/'CMakeLists.txt'
    cmake.write_text('add_executable(app src/main.cpp)\ntarget_compile_definitions(app PRIVATE FEATURE=1)\n')
    result = read_context('CMAKE', cmake, revision='a'*40, source_tree_sha='b'*40)
    assert result['status'] == 'CAPTURED_STATIC_EVIDENCE'
    assert result['execution'] == 'NOT_RUN'
    assert result['source_sha256'] == __import__('hashlib').sha256(cmake.read_bytes()).hexdigest()


@pytest.mark.parametrize('kind,text', [
    ('MAKE', 'CXXFLAGS += -Iinclude -DVALUE=1\nSRC = src/main.cpp'),
    ('MESON', "executable('app', 'src/main.cpp', cpp_args: ['-DVALUE=1'])"),
    ('BAZEL', "cc_binary(name='app', srcs=['src/main.cpp'], includes=['include'])"),
    ('COMPILATION_DATABASE', '[{"file":"src/main.cpp"}]'),
])
def test_static_context_adapters_remain_captured_not_executed(kind, text):
    result = read_context(kind, text, revision='a'*40, source_tree_sha='b'*40)
    assert result['kind'] == kind and result['execution'] == 'NOT_RUN'
    assert len(result['context_sha256']) == 64


def test_treesitter_is_optional_syntax_only_and_headers_abstain():
    result = parse_sources({'src/main.cpp': b'int main() { return 0; }', 'src/api.h': b'int f();'})
    assert result['mode'] == 'SYNTAX_ONLY'
    assert result['status'] in ('SUCCESS', 'PARTIAL', 'FAILED', 'NOT_TESTED')
    if not result['failures']:
        assert 'AMBIGUOUS_HEADER:src/api.h' in result['missing_context']
        assert all('debt' not in finding for finding in result['findings'])


def test_standalone_analysis_returns_partial_feedback_without_build_or_sonar():
    from prediction.forecasting_multilanguage.cfamily_analysis.syntax import standalone_analysis
    result = standalone_analysis({'upload/main.c': b'int main(void) { return 0; }\n',
                                 'upload/api.h': b'int api(void);\n'})
    assert result['analysis_tier'] == 'STANDALONE_SYNTAX_AND_OPTIONAL_SOURCE_ANALYSIS'
    assert result['debt']['status'] == 'UNAVAILABLE'
    assert result['forecast']['eligible'] is False
    assert 'COMPILATION_FLAGS_UNAVAILABLE' in result['coverage']['missing_context']
    assert next(row for row in result['inventory']['entries'] if row['path'].endswith('.h'))['header_ambiguous'] is True
    assert result['analyzer']['status'] == 'NOT_TESTED'


def test_preliminary_evidence_artifact_is_hash_bound_and_publishable(tmp_path):
    from prediction.forecasting_multilanguage.cfamily_analysis.syntax import standalone_analysis
    from prediction.forecasting_multilanguage.cfamily_analysis.evidence import publish_artifact, list_artifacts
    result = standalone_analysis({'src/main.cpp': b'int main() {}\n'})
    registry = tmp_path/'registry'; registry.mkdir()
    published = publish_artifact(registry, 'fixture-repo', result)
    rows = list_artifacts(registry)
    assert published['status'] == 'PUBLISHED'
    assert rows[0]['repository_id'] == 'fixture-repo'
    tampered = rows[0].copy(); tampered['analysis_sha256'] = '0'*64
    from prediction.forecasting_multilanguage.cfamily_analysis.evidence import validate_artifact
    with pytest.raises(ValueError, match='digest'):
        validate_artifact(tampered)


def test_standalone_cli_writes_a_versioned_preliminary_artifact(tmp_path):
    from contracts import read_json
    from prediction.forecasting_multilanguage.cli import main as mlmain
    source = tmp_path/'main.cpp'
    source.write_text('int main() { return 0; }\n')
    output = tmp_path/'analysis.json'
    assert mlmain(['cfamily-analyze-files', '--source', f'upload/main.cpp={source}',
                   '--repository-id', 'cli-fixture', '--output', str(output)]) == 0
    artifact = read_json(output)
    assert artifact['version'] == 'cfamily.preliminary.bundle.v1'
    assert artifact['repository_id'] == 'cli-fixture'
    assert artifact['analysis']['debt']['status'] == 'UNAVAILABLE'


def test_cppcheck_is_explicit_pinned_bounded_and_retains_machine_finding(tmp_path):
    import os
    from prediction.forecasting_multilanguage.cfamily_analysis.analysis import _cppcheck
    source = tmp_path/'src'; source.mkdir()
    (source/'main.cpp').write_text('int main() { return 0; }\n')
    executable = tmp_path/'cppcheck-fixture'
    executable.write_text('''#!/usr/bin/env python3
import sys
if '--version' in sys.argv:
    print('Cppcheck 2.17.1')
else:
    sys.stderr.write('<results><errors><error id="fixture-rule" severity="warning" msg="fixture"><location file="src/main.cpp" line="1"/></error></errors></results>')
''')
    executable.chmod(0o755)
    result = _cppcheck(str(executable), ['src/main.cpp'], cwd=tmp_path,
                       expected_version='Cppcheck 2.17.1')
    assert result['status'] == 'SUCCESS'
    assert result['version'] == 'Cppcheck 2.17.1'
    assert result['findings'] == [dict(rule='fixture-rule', severity='warning', message='fixture',
                                       file='src/main.cpp', line=1, tool='cppcheck')]
    blocked = _cppcheck(str(executable), ['src/main.cpp'], cwd=tmp_path)
    assert blocked['status'] == 'BLOCKED' and 'VERSION_PIN' in blocked['failures'][0]


def test_cppcheck_location_free_diagnostics_are_not_file_findings(tmp_path):
    from prediction.forecasting_multilanguage.cfamily_analysis.analysis import _cppcheck
    source = tmp_path/'main.cpp'
    source.write_text('int main() { return 0; }\n')
    executable = tmp_path/'cppcheck-fixture'
    executable.write_text('''#!/usr/bin/env python3
import sys
if '--version' in sys.argv:
 print('Cppcheck 2.17.1')
else:
 sys.stderr.write('<results><errors><error id="checkersReport" severity="information" msg="Active checkers"/></errors></results>')
''')
    executable.chmod(0o755)
    result = _cppcheck(str(executable), ['main.cpp'], cwd=tmp_path,
                       expected_version='Cppcheck 2.17.1')
    assert result['status'] == 'SUCCESS'
    assert result['findings'] == []
    assert result['diagnostics'][0]['file'] is None


def test_cppcheck_imports_compilation_database_without_running_commands(tmp_path):
    from prediction.forecasting_multilanguage.cfamily_analysis.analysis import _cppcheck
    source = tmp_path/'src'; source.mkdir()
    (source/'main.cpp').write_text('int main() { return 0; }\n')
    database = read_compile_database([
        dict(directory=str(tmp_path), file='src/main.cpp', arguments=['c++', '-DDEBUG=1', '-c', 'src/main.cpp']),
        dict(directory=str(tmp_path), file='src/main.cpp', arguments=['c++', '-DNDEBUG=1', '-c', 'src/main.cpp']),
    ], repository_root=tmp_path)
    build = dict(version='cfamily.build.evidence.v2', mode='COMPILATION_DATABASE',
                 compile_database=database)
    receipt = tmp_path/'cppcheck-args.txt'
    executable = tmp_path/'cppcheck-fixture'
    executable.write_text(f'''#!/usr/bin/env python3
import pathlib, sys
if '--version' in sys.argv:
 print('Cppcheck 2.17.1')
else:
 project = next(arg.split('=', 1)[1] for arg in sys.argv if arg.startswith('--project='))
 pathlib.Path({str(receipt)!r}).write_text(pathlib.Path(project).read_text())
 sys.stderr.write('<results/>')
''')
    executable.chmod(0o755)
    result = _cppcheck(str(executable), cwd=tmp_path, expected_version='Cppcheck 2.17.1',
                       build_evidence=build)
    assert result['status'] == 'SUCCESS'
    assert len(json.loads(receipt.read_text())) == 2


def test_analysis_reports_missingness_and_finding_evidence():
    inventory = build_inventory(['src/main.cpp', 'src/main.h'], roots=['src'])
    result = analyze(inventory, build_evidence(),
        dict(status='SUCCESS', complete=True, translation_units=['src/main.cpp'],
             included_headers=[], missing_context=['macro expansion context unavailable']),
        findings=[dict(rule='R1', severity='warning', file='src/main.cpp', line=3, version='fixture-1')],
        changed_paths=['src/main.h'])
    assert result['status'] == 'BLOCKED'
    assert result['missingness']['header_inclusion_not_reported'] == ['src/main.h']
    assert result['review_order']['method'] == 'NON_PROBABILISTIC'
    assert result['review_order']['widened'] is True
    assert result['findings'][0]['rule'] == 'R1'


def test_lexical_fallback_uses_public_confidence_vocabulary_and_accepts_graph_edges():
    inventory = build_inventory(['src/main.cpp', 'src/api.h'], roots=['src'])
    result = analyze(inventory, build_evidence(),
        dict(status='SUCCESS', complete=True, translation_units=['src/main.cpp'],
             included_headers=['src/api.h'], missing_context=[]),
        syntax_sources={
            'src/main.cpp': b'#include "api.h"\nint main() { return 0; }\n',
            'src/api.h': b'int api();\n',
        })
    main_facts = next(row for row in result['lexical_facts']['files'] if row['file'] == 'src/main.cpp')
    include = main_facts['includes'][0]
    assert include['confidence'] == 'INFERRED'
    assert all(edge['confidence'] in {'RESOLVED', 'INFERRED', 'UNRESOLVED', 'UNKNOWN'}
               for edge in result['graph']['edges'])
    resolved = next(edge for edge in result['graph']['edges'] if edge['kind'] == 'include')
    assert resolved['target'] == 'src/api.h' and resolved['confidence'] == 'RESOLVED'
    assert result['status'] == 'COMPLETE'


def test_analysis_widens_for_path_added_or_removed_outside_current_graph():
    inventory = build_inventory(['src/main.cpp'], roots=['src'])
    result = analyze(inventory, build_evidence(),
        dict(status='SUCCESS', complete=True, translation_units=['src/main.cpp'],
             included_headers=[], missing_context=[]), changed_paths=['src/new.cpp'])
    assert result['review_order']['widened'] is True
    assert result['review_order']['impact']['status'] == 'WIDENED'
    assert result['review_order']['impact']['changed'] == ['src/new.cpp']


def test_header_resolution_abstains_when_c_and_cpp_contexts_both_include_header(tmp_path):
    inventory = build_inventory(['src/a.c', 'src/b.cpp', 'include/shared.h'],
                                roots=['src', 'include'])
    database = read_compile_database([
        dict(directory=str(tmp_path), file='src/a.c', arguments=['clang', '-I', 'include', '-c', 'src/a.c']),
        dict(directory=str(tmp_path), file='src/b.cpp', arguments=['clang++', '-I', 'include', '-c', 'src/b.cpp']),
    ], repository_root=tmp_path)
    from prediction.forecasting_multilanguage.cfamily_analysis.inventory import resolve_header_languages
    result = resolve_header_languages(inventory, {
        'src/a.c': '#include "shared.h"\n',
        'src/b.cpp': '#include "shared.h"\n',
    }, database)
    assert result['headers']['include/shared.h']['status'] == 'AMBIGUOUS_MULTIPLE_TU_CONTEXTS'
    assert result['headers']['include/shared.h']['source_language'] is None
    assert result['semantic_resolution'] == 'NOT_CLAIMED'
