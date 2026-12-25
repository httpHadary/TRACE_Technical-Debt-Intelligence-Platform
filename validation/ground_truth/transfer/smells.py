"""Reviewed Java method extraction and baseline metrics."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
from .retrieve import token_leaves, descendants, BRANCHES, CALLS, short_call
from ..harness import digest, file_digest

def fetch(rows, cache):
    cache.mkdir(parents=True, exist_ok=True)

    def retrieve(row):
        from urllib.parse import quote
        project, revision, path = [row[k] for k in ('project', 'revision', 'path')]
        url = f'https://raw.githubusercontent.com/{project}/{revision}/{quote(path, safe="/")}'
        local = cache / digest(url)
        try:
            if not local.exists():
                with urlopen(url, timeout=20) as response:
                    raw = response.read(1_000_001)
                if len(raw) > 1_000_000:
                    return dict(row, status='SOURCE_LIMIT'), None
                local.write_bytes(raw)
            source = local.read_bytes().decode('utf-8')
        except (OSError, UnicodeError):
            return dict(row, status='SOURCE_UNAVAILABLE'), None
        a, b = row['start'], row['end']
        lines = source.split('\n')
        if not 0 < a <= b <= len(lines):
            return dict(row, status='SPAN_UNAVAILABLE'), None
        return dict(row, status='OBSERVED', blob_sha256=file_digest(local)), '\n'.join(lines[a-1:b])

    with ThreadPoolExecutor(max_workers=16) as pool:
        return list(pool.map(retrieve, rows))


def feature(source, parser):
    node = parser.parse(('class TraceScope {\n' + source + '\n}').encode()).root_node
    methods = [part for part in descendants(node) if part.type in ('method_declaration', 'constructor_declaration')]
    if not methods:
        return None
    main = methods[0]
    bodies = main.child_by_field_name('body')
    if bodies is None or main.has_error:
        return None
    tokens = tuple(token_leaves(bodies))
    if not tokens:
        return None
    text, shape, lines = zip(*tokens)
    refs = Counter()
    local_calls = 0
    for atom in descendants(bodies):
        if atom.type not in CALLS:
            continue
        receiver = atom.child_by_field_name('object')
        if receiver is None or receiver.text == b'this':
            local_calls += 1
        else:
            refs[receiver.text.decode()] += 1
    metrics = [len(set(lines)), len(tokens), sum(x.type in BRANCHES for x in descendants(bodies)),
               len(refs), max(refs.values(), default=0), local_calls, len({short_call(x) for x in descendants(bodies)
                                                                       if x.type in CALLS})]
    return text, shape, metrics
