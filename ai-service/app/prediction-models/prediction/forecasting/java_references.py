"""Syntactic qualified Java references and operator-supplied bytecode evidence."""
import re


def qualified_classes(source, known_classes):
    """Match explicitly qualified type spellings, without claiming Java binding."""
    from tree_sitter import Language, Parser
    import tree_sitter_java

    parser = Parser(Language(tree_sitter_java.language()))
    tree = parser.parse(source.encode('utf-8'))
    if tree.root_node.has_error:
        return None
    references = set()
    pending = [tree.root_node]
    while pending:
        node = pending.pop()
        kind = node.type
        if kind in ('import_declaration', 'package_declaration', 'line_comment', 'block_comment',
                    'string_literal', 'character_literal', 'text_block'):
            continue
        if kind in ('field_access', 'scoped_type_identifier'):
            candidate = node.text.decode('utf-8')
            if candidate in known_classes:
                references.add(candidate)
        pending.extend(node.named_children)
    return references


def bytecode_classes(output, known_classes, archive_name):
    """Read class-to-class links from `jdeps -verbose:class -filter:none`.

    The operator must supply the artifact or report built for the requested
    revision. This parser projects only internal supported class names.
    """
    known = set(known_classes)
    result = set()
    row = re.compile(r'^\s+([\w.$]+)\s+->\s+([\w.$]+)\s+(\S+)\s*$')
    for line in output.splitlines():
        match = row.fullmatch(line)
        if not match or match[3] != archive_name:
            continue
        source = match[1].split('$', 1)[0]
        target = match[2].split('$', 1)[0]
        if source in known and target in known and source != target:
            result.add((source, target))
    return sorted(result)
