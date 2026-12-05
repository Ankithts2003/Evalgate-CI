from __future__ import annotations

import re

from evalgate_core.schemas import RetrievedContext

_SENTENCE_RE = re.compile(r"[^.!?\n]+[.!?]?")


class ExtractiveAnswerGenerator:
    """Harmless answer-step tweak for a public PASS PR example."""

    prompt_version = "extractive-v1.1"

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
        if not contexts:
            answer = (
                "I don't have enough evidence in the retrieved documents to answer that question. "
                "Please consult the source owner or provide additional documentation."
            )
            return answer, model_version or "demo-rag-0.1.0", prompt_version or self.prompt_version

        # Keep extractive behavior; cite at most two high-overlap sentences.
        sentences = self._ranked_sentences(question, contexts)[:2]
        if not sentences:
            sentences = self._fallback_sentences(contexts)
        answer = " ".join(sentences)
        if not answer:
            answer = contexts[0].text.strip()
        sources = sorted(
            {context.source_id or context.id for context in contexts if context.source_id or context.id}
        )
        if sources:
            answer += " Sources: " + ", ".join(sources) + "."
        return answer, model_version or "demo-rag-0.1.0", prompt_version or self.prompt_version
