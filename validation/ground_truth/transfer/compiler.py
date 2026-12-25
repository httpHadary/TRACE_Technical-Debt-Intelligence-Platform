"""Java source attribution and independent bytecode observations."""
from pathlib import Path
import resource
import time
from ..harness import command

HERE = Path(__file__).parent


def rates(found, predicted, expected):
    precision = found / predicted if predicted else None
    recall = found / expected if expected else None
    f1 = 2 * found / (predicted + expected) if predicted + expected else None
    return dict(tp=found, fp=predicted - found if predicted is not None else None, fn=expected - found,
                precision=precision, recall=recall, f1=f1)



def compare(expected, actual):
    return dict(expected=sorted(expected), actual=sorted(actual), missing=sorted(expected - actual),
                extra=sorted(actual - expected), **rates(len(expected & actual), len(actual), len(expected)))


def timed(args, timeout=120):
    start = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    output = command(*args, timeout=timeout)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return output, dict(wall_seconds=time.perf_counter() - start,
                        cpu_seconds=(after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime))


def attributed(root, empty):
    output, cost = timed(('java', '--source', '17', str(HERE / 'AttributedEdges.java'), str(root), str(empty)))
    status, diagnostics, facts = None, [], []
    for row in output.splitlines():
        pieces = row.split('\t')
        if pieces[0] == 'STATUS' and len(pieces) == 3:
            status = dict(files=int(pieces[1]), errors=int(pieces[2]))
        elif pieces[0] == 'EDGE' and len(pieces) == 8:
            _, source, target, line, owner, kind, symbol, constant = pieces
            facts.append(dict(source=source, target=target, line=int(line), owner=owner, kind=kind, symbol=symbol,
                              compile_time_constant=constant == 'true'))
        elif pieces[0] == 'ERROR':
            diagnostics.append(pieces[1:])
        else:
            raise ValueError('Unrecognized Java dependency ledger output')
    if status is None:
        raise ValueError('Missing compiler coverage')
    return dict(status=status, diagnostics=diagnostics, facts=facts, resources=cost)


def bytecode(root, classes, empty):
    java_files = sorted(root.rglob('*.java'))
    _, compile_cost = timed(('javac', '--release', '17', '-proc:none', '-classpath', str(empty), '-sourcepath',
                             str(empty), '-d', str(classes), *map(str, java_files)))
    output, cost = timed(('jdeps', '-verbose:class', '-filter:none', str(classes)))
    paths = {'.'.join(path.relative_to(classes).with_suffix('').parts).split('$', 1)[0]
             for path in classes.rglob('*.class')}
    source_paths = {'.'.join(path.relative_to(root).with_suffix('').parts): path.relative_to(root).as_posix()
                    for path in java_files}
    edges = set()
    missing_class = set()
    for row in output.splitlines():
        fields = row.split()
        if len(fields) != 4 or fields[1] != '->' or fields[3] != classes.name:
            continue
        first, second = fields[0].split('$', 1)[0], fields[2].split('$', 1)[0]
        if first not in source_paths or second not in source_paths:
            missing_class.add((first, second))
        elif first != second:
            edges.add((source_paths[first], source_paths[second]))
    return dict(edges=sorted(edges), compiled_types=len(paths), unmapped=sorted(missing_class),
                resources=dict(compile=compile_cost, read=cost))


def relationship(root, work):
    classes, empty = work / 'classes', work / 'empty'
    classes.mkdir()
    empty.mkdir()
    source = attributed(root, empty)
    compiled = bytecode(root, classes, empty)
    edges = {(f['source'], f['target']) for f in source['facts']}
    return dict(source=source, bytecode=compiled, source_against_bytecode=compare(set(map(tuple, compiled['edges'])), edges),
                source_edges=sorted(edges))
