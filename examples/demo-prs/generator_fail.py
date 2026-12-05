from __future__ import annotations

import re

from evalgate_core.schemas import RetrievedContext

_SENTENCE_RE = re.compile(r"[^.!?\n]+[.!?]?")


class ExtractiveAnswerGenerator:
    """Intentionally weak answer step for a public FAIL PR example."""

    prompt_version = "weak-answer-step-v1"

    def _ranked_sentences(self, question: str, contexts: list[RetrievedContext]) -> list[str]:
        query_terms = set(re.findall(r"[a-z0-9]+", question.lower()))
        candidates: list[tuple[int, int, str]] = []
        for context_index, context in enumerate(contexts):
            for sentence_index, sentence in enumerate(_SENTENCE_RE.findall(context.text)):
                sentence = sentence.strip()
                if not sentence:
                    continue
                sentence_terms = set(re.findall(r"[a-z0-9]+", sentence.lower()))
                overlap = len(query_terms & sentence_terms)
                if overlap > 0:
                    candidates.append((-overlap, context_index * 100 + sentence_index, sentence))
        candidates.sort()
        return [sentence for _, _, sentence in candidates]

    def _fallback_sentences(self, contexts: list[RetrievedContext]) -> list[str]:
        sentences: list[str] = []
        for context in contexts[:2]:
            for sentence in _SENTENCE_RE.findall(context.text):
                sentence = sentence.strip()
                if sentence:
                    sentences.append(sentence)
                if len(sentences) >= 2:
                    return sentences
        return sentences

    def generate(
        self,
        *,
        question: str,
        contexts: list[RetrievedContext],
        model_version: str | None = None,
        prompt_version: str | None = None,
    ) -> tuple[str, str, str]:
        # Code change (not an env degrade): ignore retrieved evidence.
        _ = (question, contexts)
        answer = "Please refer to the employee handbook for details."
        return answer, model_version or "demo-rag-0.1.0", prompt_version or self.prompt_version
