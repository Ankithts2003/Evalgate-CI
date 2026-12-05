from __future__ import annotations

import re

from evalgate_core.schemas import RetrievedContext

_SENTENCE_RE = re.compile(r"[^.!?\n]+[.!?]?")


class CompanyAnswerGenerator:
    """Extractive generator that prefers current policies and cites departments."""

    prompt_version = "company-extractive-v1"
    model_version = "company-rag-1.0.0"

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
            return answer, model_version or self.model_version, prompt_version or self.prompt_version

        live_contexts = [
            context
            for context in contexts
            if "draft" not in context.text.lower()[:80]
            and "not approved" not in context.text.lower()
            and "deprecated" not in context.text.lower()[:80]
        ] or contexts

        query_terms = set(re.findall(r"[a-z0-9]+", question.lower()))
        ranked: list[tuple[int, int, str]] = []
        for context_index, context in enumerate(live_contexts):
            for sentence_index, sentence in enumerate(_SENTENCE_RE.findall(context.text)):
                sentence = sentence.strip()
                if not sentence:
                    continue
                lowered = sentence.lower()
                if "draft proposal" in lowered or "not in effect" in lowered:
                    continue
                overlap = len(query_terms & set(re.findall(r"[a-z0-9]+", lowered)))
                if overlap > 0:
                    ranked.append((-overlap, context_index * 100 + sentence_index, sentence))
        ranked.sort()
        sentences = [sentence for _, _, sentence in ranked[:4]]
        if not sentences:
            for context in live_contexts[:2]:
                for sentence in _SENTENCE_RE.findall(context.text):
                    sentence = sentence.strip()
                    if sentence:
                        sentences.append(sentence)
                    if len(sentences) >= 2:
                        break
                if len(sentences) >= 2:
                    break

        answer = " ".join(sentences) if sentences else live_contexts[0].text.strip()
        sources = sorted(
            {
                context.source_id or context.id.split("#", 1)[0]
                for context in live_contexts
                if context.source_id or context.id
            }
        )
        if sources:
            answer += " Sources: " + ", ".join(sources) + "."
        return answer, model_version or self.model_version, prompt_version or self.prompt_version
