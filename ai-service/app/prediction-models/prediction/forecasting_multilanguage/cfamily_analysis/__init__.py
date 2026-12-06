"""Offline C/C++ inventory, scope, graph and analysis helpers.

The package intentionally has no required third-party dependency.  It validates
evidence supplied by an operator and can run optional local syntax/checking
tools only when the caller explicitly supplies an executable.  It never builds,
scans, fetches, or turns file observations into a project debt value.
"""

from .inventory import (CFAMILY_ANALYSIS_VERSION, CFamilyInventory,
                        build_inventory, classify_path, reconcile_scope)
from .compile_db import (BUILD_EVIDENCE_VERSION, CompilationDatabase,
                         read_compile_database, validate_build_evidence)
from .graph import dependency_graph, reverse_impact
from .cache import CFamilyAnalysisCache, cache_key
from .analysis import analyze, tool_status
from .context import CONTEXT_VERSION, read_context, merge_contexts
from .syntax import parse_sources
from .evidence import make_artifact, validate_artifact, publish_artifact, list_artifacts
from .source import lexical_facts

__all__ = [
    'CFAMILY_ANALYSIS_VERSION', 'CFamilyInventory', 'build_inventory',
    'classify_path', 'reconcile_scope', 'BUILD_EVIDENCE_VERSION',
    'CompilationDatabase', 'read_compile_database',
    'validate_build_evidence', 'dependency_graph', 'reverse_impact',
    'CFamilyAnalysisCache', 'cache_key', 'analyze', 'tool_status',
    'CONTEXT_VERSION', 'read_context', 'merge_contexts',
    'parse_sources',
    'make_artifact', 'validate_artifact', 'publish_artifact', 'list_artifacts',
    'lexical_facts',
]
