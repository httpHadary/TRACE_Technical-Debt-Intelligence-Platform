"""Static build-context evidence adapters.

These readers consume already captured files or structured evidence.  They do
not execute CMake, Make, Meson, Bazel, a compiler, or a scanner.
"""
from pathlib import Path
import hashlib
import json
import re

from prediction.forecasting_multilanguage.contracts import digest


CONTEXT_VERSION = 'cfamily.context.v2'
SUPPORTED = ('CMAKE', 'MAKE', 'MESON', 'BAZEL', 'COMPILATION_DATABASE')


def _hash(value):
    if isinstance(value, Path):
        return hashlib.sha256(Path(value).read_bytes()).hexdigest()
    return digest(value)


def read_context(kind, value, *, revision=None, source_tree_sha=None):
    """Normalize caller-provided static context into hash-bound evidence."""
    kind = str(kind).upper()
    if kind not in SUPPORTED:
        raise ValueError('Unsupported static CFamily build context')
    if isinstance(value, Path):
        path = Path(value)
        raw = path.read_bytes()
        try:
            parsed = json.loads(raw) if path.suffix.lower() == '.json' else None
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError('Invalid structured build context') from exc
        source_hash = hashlib.sha256(raw).hexdigest()
        text = raw.decode('utf-8', errors='strict')
    else:
        parsed = value if not isinstance(value, str) else None
        source_hash = _hash(value)
        text = json.dumps(value, sort_keys=True) if not isinstance(value, str) else value
        if isinstance(text, str) and text.lstrip().startswith(('{', '[')):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                # Make malformed JSON-like compile-db evidence fail rather
                # than silently treating it as an arbitrary build script.
                if kind == 'COMPILATION_DATABASE':
                    raise ValueError('Invalid structured build context')
    if parsed is not None and not isinstance(parsed, (dict, list)):
        raise ValueError('Build context must be an object or list')
    # Keep only declarative tokens for the static summary.  Commands are
    # evidence, not instructions for this package to run.
    includes = sorted(set(re.findall(r'(?:^|\s)(?:-I|-isystem)\s*([^\s]+)', text)))
    defines = sorted(set(re.findall(r'(?:^|\s)-D([^\s]+)', text)))
    translation_units = sorted(set(re.findall(r'(?<![A-Za-z0-9_])[^\s"\']+\.(?:c|cc|cp|cpp|cxx|h|hh|hpp|hxx)(?![A-Za-z0-9_])', text, re.I)))
    return dict(version=CONTEXT_VERSION, kind=kind, revision=revision,
                source_tree_sha=source_tree_sha, source_sha256=source_hash,
                includes=includes, defines=defines, translation_units=translation_units,
                execution='NOT_RUN', status='CAPTURED_STATIC_EVIDENCE',
                context_sha256=digest(dict(kind=kind, revision=revision,
                                           source_tree_sha=source_tree_sha,
                                           source_sha256=source_hash, includes=includes,
                                           defines=defines, translation_units=translation_units)))


def merge_contexts(contexts):
    if not contexts:
        raise ValueError('At least one static build context required')
    if any(c.get('version') != CONTEXT_VERSION for c in contexts):
        raise ValueError('CFamily context v2 required')
    return dict(version=CONTEXT_VERSION, contexts=sorted(contexts, key=lambda c: c['kind']),
                includes=sorted({v for c in contexts for v in c['includes']}),
                defines=sorted({v for c in contexts for v in c['defines']}),
                translation_units=sorted({v for c in contexts for v in c['translation_units']}),
                status='CAPTURED_STATIC_EVIDENCE', context_sha256=digest(contexts))
