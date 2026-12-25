"""Optional sparse Java comment classifier. Context never replaces source coordinates."""

import re

from .context import review_comments
from .satd_service import RULES, extract_java_comments


def train(texts, labels, bigrams=True):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import make_pipeline
    from sklearn.svm import LinearSVC

    features = TfidfVectorizer(min_df=3, sublinear_tf=True, ngram_range=(1, 2 if bigrams else 1))
    return make_pipeline(features, LinearSVC(C=1, class_weight="balanced", random_state=71)).fit(
        texts, labels
    )


def intervals(tokens, group):
    """Adjacent commented-out code and prose get separate source hypotheses."""
    for token in tokens:
        yield token, "token"
    if len(tokens) < 2:
        return
    yield group, "group"
    for i, token in enumerate(tokens[1:], 1):
        payload = token["text"].removeprefix("//").strip()
        if re.search(r"[()=]", payload) and payload.endswith((";", "{")):
            if i > 1:
                yield (
                    dict(
                        start_line=tokens[0]["start_line"],
                        end_line=tokens[i - 1]["end_line"],
                        text="\n".join(t["text"] for t in tokens[:i]),
                    ),
                    "prose_prefix",
                )
            break


def candidates(source, classifier=None, threshold=0.0):
    """Yield exact tokens and distinct grouped hypotheses, with optional margins."""
    tokens = extract_java_comments(source)
    groups = review_comments(source, tokens)
    index = 0
    hypotheses = []
    for group in groups:
        members = []
        while index < len(tokens) and tokens[index]["end_line"] <= group["end_line"]:
            members.append(tokens[index])
            index += 1
        for entry, kind in intervals(members, group):
            hypotheses.append((entry, group, kind))
    if not hypotheses:
        return
    margins = (
        [None] * len(hypotheses)
        if classifier is None
        else classifier.decision_function([entry["text"] for entry, _, _ in hypotheses]).tolist()
    )
    for (entry, group, kind), margin in zip(hypotheses, margins, strict=True):
        rules = [key for key, pattern in RULES if pattern.search(entry["text"])]
        if rules or (margin is not None and margin >= threshold):
            yield dict(
                entry,
                rule_ids=rules,
                margin=margin,
                context_start=group["start_line"],
                context_end=group["end_line"],
                context_status=group["review_status"],
                evidence=kind,
            )
