"""Source-context review candidates for the revision-bound Java SATD service."""
import re

from .satd_service import RULES, extract_java_comments

_RELEASE_WORK = re.compile(r"\b(?:release notes?|changelog|release engineering|announce|announcement)\b", re.I)
_CODE_LIABILITY = re.compile(r"\b(?:FIXME|workaround|temporary|technical debt|broken|wrong|duplicate|fallback|"
                             r"unused|hardcod\w*|refactor\w*|replace|retry|timeout|missing|tests?|implement\w*)\b", re.I)


def review_comments(source, comments=None):
    """Group same-indent whole-line comments and keep weak markers inspectable.

    This is a review signal. A plain marker or a release task is not sufficient
    evidence to escalate priority. Inline comments and block comments stand alone.
    """
    tokens = extract_java_comments(source) if comments is None else comments
    source_lines = source.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    grouped = []
    previous_indent = None
    for token in tokens:
        line = source_lines[token['start_line'] - 1]
        indent = len(line) - len(line.lstrip()) if line.lstrip().startswith('//') else None
        if (indent is not None and previous_indent == indent and grouped
                and token['start_line'] == grouped[-1]['end_line'] + 1
                and token['text'].removeprefix('//').strip()
                and grouped[-1]['text'].splitlines()[-1].removeprefix('//').strip()):
            grouped[-1]['text'] += '\n' + token['text']
            grouped[-1]['end_line'] = token['end_line']
        else:
            grouped.append(dict(token))
        previous_indent = indent
    for entity in grouped:
        text = entity['text']
        rules = [name for name, pattern in RULES if pattern.search(text)]
        external = _RELEASE_WORK.search(text) and not _CODE_LIABILITY.search(text)
        if not rules:
            status = 'NO_MARKER'
        elif external:
            status = 'EXTERNAL_TASK'
        elif _CODE_LIABILITY.search(text):
            status = 'CANDIDATE'
        else:
            status = 'MARKER_ONLY'
        entity.update(review_status=status, rule_ids=rules)
    return grouped
