"""Conservative CFamily dependency graph and reverse-impact helpers."""
from collections import Counter, defaultdict, deque
from itertools import combinations

from prediction.forecasting_multilanguage.contracts import digest

_CONFIDENCE_RANK = {'UNKNOWN': 0, 'UNRESOLVED': 1, 'INFERRED': 2, 'RESOLVED': 3}


def dependency_graph(*, nodes=(), edges=(), includes=(), cochange=(),
                     context='ARCHIVED_ANALYZER_EVIDENCE'):
    """Normalize directed facts and optional historical co-change evidence.

    Co-change is evolutionary evidence, not a dependency.  It is therefore
    represented as an undirected relationship and never upgrades an unresolved
    source reference into a semantic edge.
    """
    node_set = set(nodes)
    normalized = []
    for edge in list(edges) + [dict(source=a, target=b, kind='include', confidence='INFERRED') for a, b in includes]:
        if not isinstance(edge, dict) or not isinstance(edge.get('source'), str) or not isinstance(edge.get('target'), str):
            raise ValueError('Dependency edges require source and target')
        source, target = edge['source'], edge['target']
        node_set.update((source, target))
        confidence = edge.get('confidence', 'UNKNOWN')
        if confidence not in ('RESOLVED', 'INFERRED', 'UNRESOLVED', 'UNKNOWN'):
            raise ValueError('Unknown dependency confidence')
        if type(edge.get('directed', edge.get('kind', 'dependency') not in ('cochange', 'contributor'))) is not bool:
            raise ValueError('Dependency directedness must be explicit boolean')
        if type(edge.get('weight', 1)) is not int or edge.get('weight', 1) < 1:
            raise ValueError('Dependency relationship weight must be a positive integer')
        normalized.append(dict(source=source, target=target, kind=edge.get('kind', 'dependency'),
                               confidence=confidence,
                               directed=edge.get('directed', edge.get('kind', 'dependency') not in ('cochange', 'contributor')),
                               weight=edge.get('weight', 1)))
    cochange_counts = Counter()
    event_count = 0
    if cochange is None:
        cochange = ()
    if not isinstance(cochange, (list, tuple)):
        raise ValueError('Historical co-change events must be a list')
    for event in cochange:
        if not isinstance(event, (list, tuple, set)):
            raise ValueError('Historical co-change event must list paths')
        paths = sorted(set(event))
        if any(not isinstance(path, str) or not path for path in paths):
            raise ValueError('Historical co-change paths must be nonempty strings')
        event_count += 1
        node_set.update(paths)
        for source, target in combinations(paths, 2):
            cochange_counts[(source, target)] += 1
    for (source, target), weight in cochange_counts.items():
        normalized.append(dict(source=source, target=target, kind='cochange', confidence='INFERRED',
                               directed=False, weight=weight))
    deduped = {}
    for edge in normalized:
        identity = tuple(edge[key] for key in ('source', 'target', 'kind', 'directed'))
        row = deduped.setdefault(identity, dict(source=edge['source'], target=edge['target'],
                                                kind=edge['kind'], directed=edge['directed'],
                                                confidence=edge['confidence'], weight=0))
        if _CONFIDENCE_RANK[edge['confidence']] > _CONFIDENCE_RANK[row['confidence']]:
            row['confidence'] = edge['confidence']
        row['weight'] += edge['weight']
    rows = sorted(deduped.values(), key=lambda row: (row['source'], row['target'], row['kind'], row['confidence']))
    relationship_counts = Counter(row['kind'] for row in rows)
    historical = dict(status='SUPPLIED' if event_count else 'NOT_SUPPLIED',
                      cochange_events=event_count,
                      cochange_relationships=sum(cochange_counts.values()))
    return dict(version='cfamily.graph.v2', context=context, nodes=sorted(node_set),
                edges=rows, edge_count=len(rows), relationship_counts=dict(sorted(relationship_counts.items())),
                historical=historical,
                graph_sha256=digest(dict(nodes=sorted(node_set), edges=rows,
                                         relationship_counts=dict(sorted(relationship_counts.items())),
                                         historical=historical)))


def reverse_impact(graph, changed, *, widen=False, max_nodes=10000):
    """Return confidence-tagged reverse dependants of changed paths.

    ``widen`` is the fail-safe choice when a header/config/namespace change
    makes the supplied graph incomplete.  It reports all known nodes as
    potentially impacted rather than pretending a narrow graph is complete.
    """
    if not isinstance(graph, dict) or graph.get('version') != 'cfamily.graph.v2':
        raise ValueError('CFamily graph v2 required')
    changed = sorted(set(changed))
    nodes = set(graph.get('nodes', ()))
    if widen:
        return dict(version='cfamily.impact.v2', status='WIDENED', changed=changed,
                    impacted=sorted(nodes), confidence='CONSERVATIVE_WIDENING',
                    reason='Context change requires broader review',
                    impact_sha256=digest([changed, sorted(nodes), 'WIDENED']))
    if not set(changed) <= nodes:
        raise ValueError('Changed path missing from dependency graph')
    reverse = defaultdict(list)
    for edge in graph['edges']:
        reverse[edge['target']].append(edge)
    impacted, queue, confidence = set(changed), deque(changed), 'RESOLVED'
    while queue:
        target = queue.popleft()
        for edge in reverse[target]:
            if edge['confidence'] == 'UNKNOWN':
                confidence = 'UNKNOWN'
            elif edge['confidence'] == 'UNRESOLVED' and confidence != 'UNKNOWN':
                confidence = 'UNRESOLVED'
            elif edge['confidence'] == 'INFERRED' and confidence == 'RESOLVED':
                confidence = 'INFERRED'
            if edge['source'] not in impacted:
                impacted.add(edge['source'])
                if len(impacted) > max_nodes:
                    return reverse_impact(graph, changed, widen=True, max_nodes=max_nodes)
                queue.append(edge['source'])
    return dict(version='cfamily.impact.v2', status='COMPLETE', changed=changed,
                impacted=sorted(impacted), confidence=confidence,
                impact_sha256=digest([changed, sorted(impacted), confidence]))
