"""Inspect same-revision Java dependency evidence outside historical feature generation."""
import argparse
from collections import defaultdict
from pathlib import Path

from contracts import digest, read_json, write_json
from .git import GitRepository, java_package
from .java_references import bytecode_classes, qualified_classes


def review(repo, revision, report=None):
    if repo.run('rev-parse', revision + '^{commit}').strip() != revision:
        raise ValueError('Exact full Git commit is required')
    from tree_sitter import Language, Parser
    import tree_sitter_java

    parser = Parser(Language(tree_sitter_java.language()))
    sources = {}
    classes = defaultdict(set)
    skipped = []
    for path in sorted(repo.tree(revision)):
        if not repo.production(path):
            continue
        source = repo.text(revision, path)
        if len(source.encode('utf-8')) > 2_000_000:
            skipped.append(path)
            continue
        root = parser.parse(source.encode('utf-8')).root_node
        if root.has_error:
            skipped.append(path)
            continue
        package = java_package(source)
        sources[path] = source
        for declaration in root.named_children:
            if declaration.type in {'class_declaration', 'enum_declaration', 'interface_declaration',
                                    'record_declaration', 'annotation_type_declaration'}:
                name = declaration.child_by_field_name('name').text.decode('utf-8')
                classes[f'{package}.{name}' if package else name].add(path)
    unique = {name: next(iter(paths)) for name, paths in classes.items() if len(paths) == 1}
    qualified = sorted({(path, unique[target]) for path, source in sources.items()
                        for target in qualified_classes(source, unique) or () if unique[target] != path})
    operator = None
    if report is not None:
        if set(report) != {'revision', 'archive_name', 'stdout'} or report['revision'] != revision:
            raise ValueError('Bytecode report must bind to the same Git revision')
        if not isinstance(report['stdout'], str) or not isinstance(report['archive_name'], str):
            raise ValueError('Bytecode report requires text and archive name')
        if not report['archive_name'] or any(char.isspace() for char in report['archive_name']):
            raise ValueError('Bytecode archive name must match one jdeps output column')
        if len(report['stdout'].encode('utf-8')) > 20_000_000:
            raise ValueError('Bytecode report exceeds verification budget')
        paths = bytecode_classes(report['stdout'], unique, report['archive_name'])
        operator = dict(binding='OPERATOR_REPORTED_BUILD_REVISION', report_sha256=digest(report),
                        edges=sorted({(unique[a], unique[b]) for a, b in paths if unique[a] != unique[b]}))
    return dict(revision=revision, status='PARTIAL' if skipped else 'OBSERVED', skipped_paths=skipped,
                ambiguous_classes=sorted(set(classes) - set(unique)),
                qualified_source=dict(binding='SYNTACTIC_TYPE_SPELLING', edges=qualified), bytecode=operator)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--jdeps-report', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error('--out must be new')
    report = read_json(args.jdeps_report) if args.jdeps_report else None
    write_json(args.out, review(GitRepository(args.repo), args.revision, report))


if __name__ == '__main__':
    main()
