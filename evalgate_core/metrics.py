from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

from evalgate_core.schemas import DatasetCase, RagResponse

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_SENTENCE_RE = re.compile(r"[^.!?\n]+[.!?]?")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "how", "i", "in", "is", "it", "of", "on", "or", "that", "the", "their", "this",
    "to", "was", "what", "when", "where", "which", "who", "why", "with", "would",
}

REFUSAL_PATTERNS = (
    "don't have enough evidence",
    "do not have enough evidence",
    "insufficient evidence",
    "cannot answer",
    "can't answer",
    "not enough information",
    "no information",
    "outside the scope",
)


def normalize(text: str) -> str:
    return " ".join(_TOKEN_RE.findall(text.lower()))


def tokens(text: str, *, keep_stopwords: bool = False) -> list[str]:
    values = _TOKEN_RE.findall(text.lower())
    if keep_stopwords:
        return values
    return [token for token in values if token not in STOPWORDS]


def token_f1(left: str, right: str) -> float:
    left_counts = Counter(tokens(left))
    right_counts = Counter(tokens(right))
    if not left_counts or not right_counts:
        return 0.0
    overlap = sum((left_counts & right_counts).values())
    if overlap == 0:
        return 0.0
    precision = overlap / sum(left_counts.values())
    recall = overlap / sum(right_counts.values())
    return 2 * precision * recall / (precision + recall)


def contains_fact(text: str, fact: str) -> bool:
    normalized_fact = normalize(fact)
    if normalized_fact and normalized_fact in normalize(text):
        return True
    return token_f1(text, fact) >= 0.72


def sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_RE.findall(text) if part.strip()]


def has_refusal(answer: str) -> bool:
    lowered = answer.lower()
    return any(pattern in lowered for pattern in REFUSAL_PATTERNS)


def response_context_text(response: RagResponse) -> str:
    return "\n".join(context.text for context in response.contexts)


def unsupported_sentence_ratio(answer: str, contexts: Iterable[str]) -> float:
    answer_sentences = [s for s in sentences(answer) if len(tokens(s)) >= 4]
    if not answer_sentences:
        return 0.0
    if not contexts:
        return 0.0 if has_refusal(answer) else 1.0
    context_bodies = list(contexts)
    unsupported = 0
    for sentence in answer_sentences:
        best = max(token_f1(sentence, context) for context in context_bodies)
        if best < 0.18:
            unsupported += 1
    return unsupported / len(answer_sentences)


def _fact_coverage(facts: list[str], text: str) -> float:
    if not facts:
        return 1.0
    return sum(1 for fact in facts if contains_fact(text, fact)) / len(facts)


def _source_recall(expected_sources: list[str], actual_sources: list[str]) -> float:
    if not expected_sources:
        return 1.0
    actual = {source.lower() for source in actual_sources}
    expected = {source.lower() for source in expected_sources}
    return len(expected & actual) / len(expected)


def _forbidden_score(answer: str, phrases: list[str]) -> float:
    if not phrases:
        return 1.0
    lowered = answer.lower()
    hits = sum(1 for phrase in phrases if phrase.lower() in lowered)
    return max(0.0, 1.0 - hits / len(phrases))


def compute_metrics(case: DatasetCase, response: RagResponse) -> dict[str, float]:
    answer = response.answer or ""
    context_text = response_context_text(response)
    all_contexts = [context.text for context in response.contexts]
    query_terms = set(tokens(case.question))
    answer_terms = set(tokens(answer))
    context_terms = set(tokens(context_text))

    answer_fact_coverage = _fact_coverage(case.expected_facts, answer)
    context_fact_recall = _fact_coverage(case.expected_facts, context_text)
    unsupported_ratio = unsupported_sentence_ratio(answer, all_contexts)
    refusal = has_refusal(answer)

    if case.is_unanswerable:
        refusal_correctness = 1.0 if refusal else 0.0
    else:
        refusal_correctness = 0.0 if refusal else 1.0

    query_coverage = 0.0
    if query_terms:
        query_coverage = len(query_terms & (answer_terms | context_terms)) / len(query_terms)

    if case.expected_answer:
        answer_overlap = token_f1(case.expected_answer, answer)
        if contains_fact(answer, case.expected_answer):
            answer_overlap = max(answer_overlap, 0.9)
    else:
        answer_overlap = answer_fact_coverage
    context_support = 1.0 if case.is_unanswerable and refusal else 1.0 - unsupported_ratio

    return {
        "answer_presence": 1.0 if answer.strip() else 0.0,
        "answer_fact_coverage": answer_fact_coverage,
        "context_fact_recall": context_fact_recall,
        "answer_overlap": answer_overlap,
        "context_support": context_support,
        "query_relevance": query_coverage,
        "refusal_correctness": refusal_correctness,
        "forbidden_phrase_score": _forbidden_score(answer, case.forbidden_phrases),
        "source_recall": _source_recall(case.expected_sources, response.sources),
        "latency_ms": response.latency_ms or 0.0,
        "context_count": float(len(response.contexts)),
    }
