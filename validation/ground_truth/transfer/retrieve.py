"""Frozen lexical baseline restricted to Java source inputs."""
from dataclasses import dataclass
import re
from tree_sitter import Language, Parser

MAX_FILE_BYTES = 256_000
MAX_UNITS = 1200
SPAN_TOKENS = 2400
MIN_SHINGLE = 5
MIN_METHOD_TOKENS = 12
FUNCTIONS = {'function_declaration', 'function_definition', 'method_declaration',
             'constructor_declaration', 'method_definition'}
COMMENTS = {'comment', 'line_comment', 'block_comment'}
BRANCHES = {'if_statement', 'for_statement', 'enhanced_for_statement', 'while_statement',
            'do_statement', 'try_statement', 'catch_clause', 'except_clause', 'switch_rule',
            'switch_case', 'match_statement', 'ternary_expression', 'conditional_expression'}
CALLS = {'call', 'call_expression', 'method_invocation', 'object_creation_expression'}
BODY_START = {'class_declaration', 'class_definition', 'interface_declaration', 'struct_specifier'}
MARKER = re.compile(r'\b(?:TODO|FIXME|XXX|HACK|workaround|technical debt|temporary)\b', re.I)
PATTERN = re.compile(r'[A-Za-z_$][\w$]*\Z')


def parser_for(suffix):
    if suffix != ".java":
        raise ValueError(f"Unsupported Java source suffix {suffix}")
    import tree_sitter_java
    return Parser(Language(tree_sitter_java.language()))


def node_text(node):
    return node.text.decode('utf-8') if node is not None else ''


def descendants(node):
    stack = [node]
    while stack:
        child = stack.pop()
        yield child
        stack.extend(reversed(child.children))


def short_call(node):
    target = (node.child_by_field_name('name') or node.child_by_field_name('function')
              or node.child_by_field_name('type'))
    value = node_text(target).rsplit('.', 1)[-1]
    return value if PATTERN.fullmatch(value) else ''


def token_leaves(body):
    stack = [body]
    size = 0
    while stack and size < SPAN_TOKENS:
        current = stack.pop()
        if current.type in COMMENTS:
            continue
        if current.child_count and current.type not in {
            'string', 'string_literal', 'template_string', 'character_literal', 'regex'
        }:
            stack.extend(reversed(current.children))
            continue
        value = node_text(current)
        if not value or current.is_missing:
            continue
        if current.type in {'identifier', 'field_identifier', 'type_identifier', 'property_identifier',
                            'shorthand_property_identifier', 'shorthand_property_identifier_pattern'}:
            shaped = '<name>'
        elif current.type in {'string', 'string_literal', 'template_string', 'character_literal', 'regex'}:
            shaped = '<str>'
        elif current.type.endswith('_literal') or current.type in {'number', 'integer', 'float'}:
            shaped = '<literal>'
        else:
            shaped = value
        size += 1
        yield value, shaped, current.start_point.row + 1


@dataclass
class Unit:
    path: str
    name: str
    owner: str
    start: int
    end: int
    tokens: tuple
    types: tuple
    lines: tuple
    branch_count: int
    calls: tuple
    markers: tuple
    source: str

    @property
    def identity(self):
        return f'{self.path}:{self.start}:{self.name}'

    def locator(self):
        return dict(id=self.identity, path=self.path, owner=self.owner, name=self.name, start=self.start, end=self.end)


def extract(path, raw, parser):
    if len(raw) > MAX_FILE_BYTES:
        return [], 'SIZE_LIMIT'
    try:
        raw.decode('utf-8')
    except UnicodeDecodeError:
        return [], 'ENCODING_UNSUPPORTED'
    root = parser.parse(raw).root_node
    result = []
    for node in descendants(root):
        if node.type not in FUNCTIONS and node.type not in {'arrow_function', 'function_expression'}:
            continue
        name = node.child_by_field_name('name')
        if name is None and node.parent and node.parent.type == 'variable_declarator':
            name = node.parent.child_by_field_name('name')
        body = node.child_by_field_name('body')
        if name is None or body is None or body.has_error:
            continue
        tokens = tuple(token_leaves(body))
        if len(tokens) < MIN_METHOD_TOKENS:
            continue
        lexical, shapes, lines = zip(*tokens)
        controls, calls, markers = 0, set(), []
        for item in descendants(body):
            controls += item.type in BRANCHES
            if item.type in CALLS and (call := short_call(item)):
                calls.add(call)
            if item.type in COMMENTS and MARKER.search(node_text(item)):
                markers.append(item.start_point.row + 1)
        ancestor = node.parent
        names = []
        while ancestor is not None:
            if ancestor.type in FUNCTIONS | BODY_START:
                owner = node_text(ancestor.child_by_field_name('name'))
                if owner:
                    names.append(owner)
            ancestor = ancestor.parent
        result.append(Unit(path, node_text(name), '.'.join(reversed(names)), node.start_point.row + 1,
                           node.end_point.row + 1, lexical, shapes, lines, controls, tuple(sorted(calls)),
                           tuple(markers), node_text(node)))
    return result, 'PARTIAL_PARSE' if root.has_error else 'OBSERVED'
