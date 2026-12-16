"""Conservative source evidence for maintenance review, without executing source."""
from collections import defaultdict
from pathlib import PurePosixPath

POLICY = 'actionable-source-v1'
LIMIT = 256 * 1024
GRADES = {'DEFERRED_CALLBACK': 3,
          'COPIED_LOCAL_POLICY': 2, 'REPEATED_PURE_PREDICATE': 1}
EXTENSIONS = {'.java'}


def finding(rule, category, line, unit, reason, remediation, related_line=None):
    return dict(rule=rule, category=category, start=line, end=line, unit=unit,
                justification=reason, remediation=remediation, related_line=related_line)


def text(node):
    return node.text.decode('utf-8') if node is not None else ''


def children(node):
    return [child for child in node.named_children if child.type not in {'line_comment', 'block_comment', 'comment'}]


def walk(node):
    pending = [node]
    while pending:
        part = pending.pop()
        yield part
        pending.extend(reversed(children(part)))


def line(node):
    return node.start_point.row + 1


def single_return(method):
    body = method.child_by_field_name('body')
    statements = children(body) if body else []
    if len(statements) == 1 and statements[0].type == 'return_statement' and len(children(statements[0])) == 1:
        return statements[0], children(statements[0])[0]
    return None, None


def signature(method):
    params = method.child_by_field_name('parameters')
    values = []
    for param in children(params) if params else []:
        if param.type == 'formal_parameter':
            values.append((text(param.child_by_field_name('name')), text(param.child_by_field_name('type'))))
        else:
            return ()
    return tuple(values)


def expression_key(node, params, constant=None, used=None):
    kind, value = node.type, text(node)
    if kind == 'identifier' and value in params:
        return 'arg', params[value]
    if kind == 'identifier' and constant and value == constant[0] and used is not None:
        used.add(value)
        return 'number', constant[1]
    if kind in {'decimal_integer_literal', 'number'}:
        return 'number', value
    parts = [expression_key(child, params, constant, used) for child in node.children
             if child.type not in {'comment', 'line_comment', 'block_comment'}]
    return kind, tuple(parts) if parts else value


def copied_policy(scope, methods):
    constants = {}
    for node in children(scope):
        modifiers = next((row for row in children(node) if row.type == 'modifiers'), None)
        if node.type != 'field_declaration' or not {'private', 'static', 'final'} <= set(text(modifiers).split()):
            continue
        for child in children(node):
            if child.type != 'variable_declarator':
                continue
            value = child.child_by_field_name('value')
            if value and value.type in {'decimal_integer_literal', 'number'}:
                constants[text(child.child_by_field_name('name'))] = text(value)
    if not constants:
        return
    copies, canonical = defaultdict(list), defaultdict(list)
    for method in methods:
        if not any('static' in text(x).split() for x in children(method) if x.type == 'modifiers'):
            continue
        statement, expr = single_return(method)
        params = signature(method)
        if expr is None or not params or expr.type not in {'binary_expression', 'ternary_expression',
                                                             'method_invocation', 'call_expression'}:
            continue
        identifiers = {text(part) for part in walk(expr) if part.type == 'identifier'}
        if not identifiers & {name for name, _ in params}:
            continue
        unit = text(method.child_by_field_name('name'))
        if not unit:
            continue
        names = {name: i for i, (name, _) in enumerate(params)}
        types = tuple(kind for _, kind in params)
        copies[(types, expression_key(expr, names))].append((unit, line(statement)))
        for candidate in sorted((identifiers & constants.keys()) - names.keys()):
            used = set()
            key = expression_key(expr, names, (candidate, constants[candidate]), used)
            if used:
                canonical[(types, key)].append((unit, line(statement)))
    for key, match in copies.items():
        backing = canonical.get(key, [])
        if len(backing) != 1:
            continue
        shared, target = backing[0]
        for unit, row in match:
            if unit != shared:
                yield finding('COPIED_LOCAL_POLICY', 'code', row, unit,
                              f'This expression copies {shared} with the current value in place of its named constant.',
                              f'Check whether the policies must change together. If so, delegate to {shared}.', target)


def string_disjunction(expression, known, terms):
    if expression.type == 'binary_expression' and text(expression.child_by_field_name('operator')) == '||':
        return all(string_disjunction(expression.child_by_field_name(side), known, terms)
                   for side in ('left', 'right'))
    if expression.type != 'method_invocation':
        return False
    name = text(expression.child_by_field_name('name'))
    receiver = text(expression.child_by_field_name('object'))
    args = children(expression.child_by_field_name('arguments'))
    if receiver not in known or not ((name == 'isEmpty' and not args) or
                                    (name == 'matches' and len(args) == 1 and args[0].type == 'string_literal')):
        return False
    terms.append((receiver, name, tuple(text(arg) for arg in args)))
    return True


def java_method_evidence(method, comments):
    statement, expression = single_return(method)
    if statement is None:
        return
    params = dict(signature(method))
    unit = text(method.child_by_field_name('name'))
    terms = []
    if string_disjunction(expression, {name for name, kind in params.items() if kind in ('String', 'java.lang.String')}, terms):
        if len(terms) != len(set(terms)):
            yield finding('REPEATED_PURE_PREDICATE', 'code', line(statement), unit,
                          'The short-circuit expression repeats the same supported String predicate on unchanged inputs.',
                          'Remove the repeated predicate after confirming the supported String type resolves as expected.')
    acknowledged = [comment for comment in comments if comment['review_status'] == 'CANDIDATE'
                    and line(method) <= comment['start_line'] <= line(statement)]
    callbacks = {name for name, kind in params.items() if kind.rsplit('.', 1)[-1] in {'IntUnaryOperator', 'LongUnaryOperator'}}
    if expression.type == 'identifier' and text(expression) in params:
        for callback in sorted(callbacks):
            hit = next((row for row in acknowledged if callback in row['text'].split()), None)
            if hit:
                yield finding('DEFERRED_CALLBACK', 'defect', line(statement), unit,
                              f'The method returns its input and the source explicitly admits deferring {callback}.',
                              'Confirm the callback contract and apply it before returning. Preserve the public signature.',
                              hit['start_line'])


def analyze(path, source):
    """Return Java review evidence and coverage for an exact Git blob."""
    if PurePosixPath(path).suffix not in EXTENSIONS:
        return dict(status='UNSUPPORTED', findings=[], acknowledgments=[])
    raw = source.encode('utf-8')
    if len(raw) > LIMIT:
        return dict(status='PARTIAL', reason='SOURCE_LIMIT', findings=[], acknowledgments=[])
    try:
        import tree_sitter_java
        from tree_sitter import Language, Parser
        from app.satd.context import review_comments
        from app.satd.satd_service import ExtractionUnavailable

        root = Parser(Language(tree_sitter_java.language())).parse(raw).root_node
        if root.has_error:
            raise ValueError('SOURCE_PARSE_ERROR')
        try:
            comments = review_comments(source)
        except ExtractionUnavailable as exc:
            raise ValueError(exc.code) from exc
        findings = []
        for scope in (node for node in walk(root) if node.type == 'class_body'):
            methods = [node for node in children(scope) if node.type == 'method_declaration']
            findings.extend(copied_policy(scope, methods))
            for method in methods:
                findings.extend(java_method_evidence(method, comments))
    except (SyntaxError, ValueError, ImportError, RecursionError) as exc:
        return dict(status='PARTIAL', reason=type(exc).__name__, findings=[], acknowledgments=[])
    return dict(status='OBSERVED', findings=sorted(findings, key=lambda row: (row['start'], row['rule'])),
                acknowledgments=[row for row in comments if row['rule_ids']])


def priority(evidence):
    findings = evidence['findings']
    maximum = max((GRADES[row['rule']] for row in findings), default=0)
    score = maximum * 100 + min(99, len(findings)) if maximum else 0
    level = {0: 'Low', 1: 'Medium', 2: 'Medium', 3: 'High'}[maximum] if evidence['status'] == 'OBSERVED' else 'Unknown'
    return dict(level=level, status='EVIDENCE_SUFFICIENT' if level != 'Unknown' else 'INSUFFICIENT_EVIDENCE',
                heuristic=POLICY, score=score if level != 'Unknown' else None,
                reason='Ranked by explicit source findings and their evidence class.' if findings else
                       'No actionable finding was produced by the available source checks.')
