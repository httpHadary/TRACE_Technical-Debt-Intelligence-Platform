"""Build-free lexical CFamily facts, explicitly weaker than parsed syntax."""
import re

from contracts import source_path
from prediction.forecasting_multilanguage.contracts import digest

MAX_FILE_BYTES = 2_000_000
MAX_FILES = 256
_DIRECTIVE = re.compile(r'^\s*#\s*(include|include_next|define|undef|if|ifdef|ifndef|elif|else|endif|pragma|error|warning)\b(.*)$')
_INCLUDE = re.compile(r'^\s*#\s*(include|include_next)\s*([<\"])([^>\"]+)[>\"]')


def lexical_facts(sources):
    """Extract line-oriented includes/macros and local source counts.

    This does not expand macros, follow transitive includes, tokenize the full
    grammar or resolve symbols. Every dependency result is explicitly lexical.
    """
    if not isinstance(sources, dict) or not sources or len(sources) > MAX_FILES:
        raise ValueError('Bounded nonempty CFamily source mapping required')
    total = 0
    output = []
    for path, raw in sorted(sources.items()):
        source_path(path)
        if not isinstance(raw, bytes): raise ValueError('Source content must be bytes')
        total += len(raw)
        if len(raw) > MAX_FILE_BYTES or total > MAX_FILE_BYTES * MAX_FILES:
            raise ValueError('CFamily lexical source input limit exceeded')
        if b'\0' in raw:
            output.append(dict(file=path, status='BINARY', source_sha256=digest(raw.hex()),
                               includes=[], macros=[], directives=[], metrics=None,
                               missing_context=['BINARY_SOURCE']))
            continue
        text = raw.decode('utf-8', errors='replace')
        lines = text.splitlines()
        includes, macros, directives = [], [], []
        for number, line in enumerate(lines, 1):
            directive = _DIRECTIVE.match(line)
            if not directive: continue
            kind, value = directive.group(1), directive.group(2).strip()
            directives.append(dict(kind=kind, line=number, text=value[:512]))
            if kind in ('include', 'include_next'):
                match = _INCLUDE.match(line)
                if match:
                    includes.append(dict(target=match.group(3), form='quoted' if match.group(2) == '"' else 'system',
                                         directive=kind, line=number, confidence='INFERRED'))
                else:
                    includes.append(dict(target=value[:512], form='macro_or_invalid',
                                         directive=kind, line=number, confidence='UNRESOLVED'))
            elif kind in ('define', 'undef'):
                name = value.split('(', 1)[0].split(None, 1)[0] if value else ''
                if name:
                    macros.append(dict(kind=kind, name=name, line=number, value=value[:512],
                                       confidence='LEXICAL'))
        nonblank = sum(bool(line.strip()) for line in lines)
        output.append(dict(file=path, status='LEXICAL_ONLY', source_sha256=digest(raw.hex()),
                           includes=includes, macros=macros, directives=directives,
                           metrics=dict(total_lines=len(lines), nonblank_lines=nonblank,
                                        directive_lines=len(directives), include_count=len(includes),
                                        macro_directive_count=len(macros)),
                           missing_context=['NO_PARSER_BINDINGS_OR_TYPE_RESOLUTION',
                                            'PREPROCESSOR_BRANCHES_NOT_EVALUATED']))
    return dict(version='cfamily.lexical-facts.v1', status='LEXICAL_ONLY', files=output,
                lexical_completeness='NO_SEMANTIC_OR_TRANSITIVE_CLAIM',
                facts_sha256=digest(output))
