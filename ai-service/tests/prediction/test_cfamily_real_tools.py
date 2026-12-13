"""Opt-in smoke tests for genuinely installed local CFamily tools.

These tests never install or fetch tools.  Set the executable/version variables
only in an operator-controlled verification environment.
"""
import os
from pathlib import Path

import pytest

from prediction.forecasting_multilanguage.cfamily_analysis.analysis import _cppcheck
from prediction.forecasting_multilanguage.cfamily_analysis.compile_db import read_compile_database
from prediction.forecasting_multilanguage.cfamily_analysis.syntax import parse_sources, standalone_analysis


CPPcheck = os.environ.get('CFAMILY_CPPCHECK_EXECUTABLE')
CPPcheck_version = os.environ.get('CFAMILY_CPPCHECK_VERSION')


def test_pinned_treesitter_parses_real_c_cpp_and_context_selected_header():
    result = parse_sources({
        'src/main.c': b'int main(void) { return 0; }\n',
        'src/main.cpp': b'int run() { return 0; }\n',
        'include/api.h': b'int api(void);\n',
    }, header_languages={'include/api.h': 'c'})
    if result['status'] == 'NOT_TESTED':
        pytest.skip('Pinned Tree-sitter packages are not installed in this environment')
    assert result['status'] == 'SUCCESS'
    assert result['tool_version'] == 'tree-sitter=0.25.2;tree-sitter-c=0.24.1;tree-sitter-cpp=0.23.4'
    assert {row['file'] for row in result['syntax_facts']} == {
        'src/main.c', 'src/main.cpp', 'include/api.h'}
    assert all(row['metrics']['parse_error_count'] == 0 for row in result['syntax_facts'])


@pytest.mark.skipif(not CPPcheck or not CPPcheck_version,
                    reason='Set CFAMILY_CPPCHECK_EXECUTABLE and CFAMILY_CPPCHECK_VERSION')
def test_real_cppcheck_analyzes_c_cpp_compile_database_without_building(tmp_path):
    (tmp_path/'src').mkdir()
    (tmp_path/'src/main.c').write_text('int f(void) { int value; return value; }\n')
    (tmp_path/'src/main.cpp').write_text('int g() { int value; return value; }\n')
    database = read_compile_database([
        dict(directory=str(tmp_path), file='src/main.c',
             arguments=['gcc', '-c', 'src/main.c']),
        dict(directory=str(tmp_path), file='src/main.cpp',
             arguments=['g++', '-c', 'src/main.cpp']),
    ], repository_root=tmp_path)
    result = _cppcheck(CPPcheck, cwd=tmp_path, expected_version=CPPcheck_version,
                       build_evidence={
                           'version': 'cfamily.build.evidence.v2',
                           'mode': 'COMPILATION_DATABASE',
                           'compile_database': database,
                       })
    assert result['status'] == 'SUCCESS'
    assert result['version'] == CPPcheck_version
    assert {'src/main.c', 'src/main.cpp'} <= {row['file'] for row in result['findings']}
    assert any(row['rule'] == 'uninitvar' for row in result['findings'])
    assert all(row['file'] is None for row in result['diagnostics'])


@pytest.mark.skipif(not CPPcheck or not CPPcheck_version,
                    reason='Set CFAMILY_CPPCHECK_EXECUTABLE and CFAMILY_CPPCHECK_VERSION')
def test_real_standalone_analysis_keeps_native_debt_and_forecast_unavailable():
    result = standalone_analysis({
        'src/main.c': b'#include "../include/api.h"\nint f(void) { int value; return value; }\n',
        'src/main.cpp': b'#include "../include/api.h"\nint g() { int value; return value; }\n',
        'include/api.h': b'int api(void);\n',
    }, header_languages={'include/api.h': 'c'}, cppcheck_executable=CPPcheck,
       cppcheck_version=CPPcheck_version)
    assert result['status'] == 'AVAILABLE'
    assert result['syntax']['status'] == 'SUCCESS'
    assert result['analyzer']['status'] == 'SUCCESS'
    assert result['findings']
    assert result['debt']['status'] == 'UNAVAILABLE'
    assert result['native_execution']['status'] == 'BLOCKED_LICENSE'
    assert result['forecast']['eligible'] is False
    assert result['graph']['edges'][0]['confidence'] == 'RESOLVED'
