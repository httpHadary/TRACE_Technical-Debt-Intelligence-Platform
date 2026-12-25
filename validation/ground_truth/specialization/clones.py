"""Bounded lexical clone retrieval. Findings are candidate evidence for review."""
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from hashlib import blake2b, sha256
from itertools import islice
from pathlib import Path

from ..transfer.retrieve import SPAN_TOKENS, extract, parser_for

SHINGLE = 7
WINDOW = 6
POSTING_LIMIT = 32
VERIFICATION_LIMIT = 32
MIN_SPAN = SHINGLE + WINDOW - 1


@dataclass(frozen=True)
class Match:
    left: int
    right: int
    length: int


def signature(tokens):
    # Language tokens cannot contain separators ambiguously with a length prefix.
    return b''.join(f'{len(token)}:'.encode() + token.encode() for token in tokens)


def minimizers(tokens):
    """Rightmost minimum in each window, emitting a position only once."""
    active = deque()
    previous = -1
    for position in range(len(tokens) - SHINGLE + 1):
        raw = signature(tokens[position:position + SHINGLE])
        key = blake2b(raw, digest_size=8).digest()
        while active and active[-1][0] >= key:
            active.pop()
        active.append((key, position))
        if active[0][1] <= position - WINDOW:
            active.popleft()
        if position >= WINDOW - 1 and active[0][1] != previous:
            key, previous = active[0]
            yield key, previous


def extend(left, right, a, b):
    if left[a:a + SHINGLE] != right[b:b + SHINGLE]:
        return None
    end = a + SHINGLE
    while end < len(left) and b + end - a < len(right) and left[end] == right[b + end - a]:
        end += 1
    while a > 0 and b > 0 and left[a - 1] == right[b - 1]:
        a -= 1
        b -= 1
    return Match(a, b, end - a)


def inventory(documents):
    units, parsers, ledger = [], {}, Counter()
    for path, raw in sorted(documents.items()):
        extension = Path(path).suffix
        if extension not in parsers:
            parsers[extension] = parser_for(extension)
        extracted, status = extract(path, raw, parsers[extension])
        units.extend(extracted)
        ledger[status] += 1
    return units, dict(source_states=ledger, token_limit_reached=sum(len(u.tokens) == SPAN_TOKENS for u in units),
                       units=len(units))


def registry(units, rows, key, first, second, match):
    a, b = units[first], units[second]
    pair = []
    for unit, start in ((a, match.left), (b, match.right)):
        occurrence = f'{unit.identity}@{start}'
        rows[key][occurrence] = dict(**unit.locator(), occurrence=occurrence, span_start=unit.lines[start],
                                    span_end=unit.lines[start + match.length - 1], body_tokens=len(unit.tokens))
        pair.append(occurrence)
    return tuple(pair)


def groups(ledger, lengths, links):
    return [dict(id=key, tokens=lengths[key], locations=list(rows.values()), verified_pairs=sorted(links[key]))
            for key, rows in ledger.items()]


def overlaps(a, b):
    return a.path == b.path and a.start <= b.end and b.start <= a.end


def exact_bodies(units):
    index = defaultdict(list)
    for i, unit in enumerate(units):
        if len(unit.tokens) >= MIN_SPAN:
            key = sha256(signature(unit.tokens)).hexdigest()
            index[key].append(i)
    # Single full-body equality class, represented by disjoint pair witnesses.
    ledger, links, lengths = defaultdict(dict), defaultdict(set), {}
    for key, indexes in index.items():
        if len(indexes) < 2:
            continue
        # Only the small exact baseline queue is materialized as pair witnesses.
        for slot, first in enumerate(indexes):
            for second in islice(indexes, slot + 1, slot + 1 + VERIFICATION_LIMIT):
                if overlaps(units[first], units[second]):
                    continue
                length = len(units[first].tokens)
                lengths[key] = length
                links[key].add(registry(units, ledger, key, first, second, Match(0, 0, length)))
    return groups(ledger, lengths, links)


def indexed_spans(units):
    positions = [list(minimizers(unit.tokens)) for unit in units]
    index, saturated = defaultdict(list), set()
    for i, fingerprints in enumerate(positions):
        for key, pos in fingerprints:
            if key in saturated:
                continue
            hits = index[key]
            if len(hits) == POSTING_LIMIT:
                saturated.add(key)
                del index[key]
            else:
                hits.append((i, pos))

    ledger, lengths, links = defaultdict(dict), {}, defaultdict(set)
    counts = Counter(fingerprints=sum(map(len, positions)), retained_keys=len(index),
                     retained_postings=sum(map(len, index.values())), saturated_keys=len(saturated))
    for first, fingerprints in enumerate(positions):
        a = units[first]
        alignments = {}
        for key, apos in fingerprints:
            for second, bpos in index.get(key, ()):
                if second <= first or overlaps(a, units[second]):
                    continue
                counts['posting_contacts'] += 1
                alignments.setdefault(second, []).append((apos, bpos))
        counts['considered_pairs'] += len(alignments)
        peers = sorted(alignments, key=lambda i: (-len(alignments[i]), units[i].identity))
        counts['unverified_after_pair_cap'] += max(0, len(peers) - VERIFICATION_LIMIT)
        for second in peers[:VERIFICATION_LIMIT]:
            counts['verified_pairs'] += 1
            covered_until, best = {}, None
            b = units[second]
            for apos, bpos in sorted(alignments[second]):
                diagonal = bpos - apos
                if apos + SHINGLE <= covered_until.get(diagonal, 0):
                    continue
                block = extend(a.tokens, b.tokens, apos, bpos)
                if block is None:
                    continue
                covered_until[diagonal] = block.left + block.length
                if best is None or block.length > best.length:
                    best = block
            if best is None or best.length < MIN_SPAN:
                continue
            key = sha256(signature(a.tokens[best.left:best.left + best.length])).hexdigest()
            # Retain occurrences as separate evidence across repeated spans in one unit.
            # The public evidence identity includes the start line within that unit.
            lengths[key] = best.length
            links[key].add(registry(units, ledger, key, first, second, best))
    return groups(ledger, lengths, links), dict(counts)


def queue(rows, ordering='length', cochange=None):
    if ordering == 'history':
        rows = [row for row in rows if (cochange or {}).get(row['id'], 0) >= 2]
    if ordering == 'coverage':
        def priority(row):
            fraction = row['tokens'] / max(x['body_tokens'] for x in row['locations'])
            return -fraction, -row['tokens'], row['id']
    else:
        def priority(row):
            return -row['tokens'], row['id']
    return sorted(rows, key=priority)
