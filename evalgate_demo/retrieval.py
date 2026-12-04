from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from evalgate_core.metrics import STOPWORDS as BASE_STOPWORDS
from evalgate_core.schemas import RetrievedContext

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_IGNORED_QUERY_TOKENS = BASE_STOPWORDS | {
    "am", "are", "be", "been", "being", "did", "do", "does", "how", "much", "must",
    "new", "should", "was", "were", "what", "when", "where", "which", "who", "why",
}


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def chunk_text(text: str, *, max_chars: int = 700) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    for paragraph in paragraphs or [text.strip()]:
        if len(paragraph) <= max_chars:
            chunks.append(paragraph)
            continue
        sentences = re.split(r"(?<=[.!?])\s+", paragraph)
        current = ""
        for sentence in sentences:
            candidate = f"{current} {sentence}".strip()
            if current and len(candidate) > max_chars:
                chunks.append(current)
                current = sentence
            else:
                current = candidate
        if current:
            chunks.append(current)
    return chunks or [text.strip()]


@dataclass
class Document:
    id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class IndexedChunk:
    id: str
    document_id: str
    text: str
    tokens: list[str]
    metadata: dict[str, Any]


class BM25Index:
    def __init__(self, *, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.chunks: dict[str, IndexedChunk] = {}
        self.doc_freq: Counter[str] = Counter()
        self.avgdl = 0.0

    def add_chunk(self, chunk_id: str, document_id: str, text: str, metadata: dict[str, Any] | None = None) -> None:
        tokens = tokenize(text)
        self.chunks[chunk_id] = IndexedChunk(
            id=chunk_id,
            document_id=document_id,
            text=text,
            tokens=tokens,
            metadata=metadata or {},
        )
        for token in set(tokens):
            self.doc_freq[token] += 1
        self._recalculate_average()

    def _recalculate_average(self) -> None:
        if not self.chunks:
            self.avgdl = 0.0
            return
        self.avgdl = sum(len(chunk.tokens) for chunk in self.chunks.values()) / len(self.chunks)

    def search(self, query: str, *, top_k: int = 5) -> list[RetrievedContext]:
        query_terms = [
            token
            for token in tokenize(query)
            if len(token) > 1 and token not in _IGNORED_QUERY_TOKENS
        ]
        query_terms = list(dict.fromkeys(query_terms))
        if not query_terms or not self.chunks:
            return []
        min_matches = 1 if len(query_terms) <= 2 else 2
        n_docs = len(self.chunks)
        results: list[RetrievedContext] = []
        for chunk in self.chunks.values():
            tf = Counter(chunk.tokens)
            matched_terms = {token for token in query_terms if tf.get(token)}
            if len(matched_terms) < min_matches:
                continue
            dl = len(chunk.tokens) or 1
            score = 0.0
            for token in matched_terms:
                frequency = tf[token]
                df = self.doc_freq.get(token, 0)
                idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
                denominator = frequency + self.k1 * (1 - self.b + self.b * dl / max(self.avgdl, 1e-9))
                score += idf * (frequency * (self.k1 + 1)) / denominator
            if score > 0:
                results.append(
                    RetrievedContext(
                        id=chunk.id,
                        text=chunk.text,
                        score=round(score, 6),
                        source_id=chunk.document_id,
                        metadata={**chunk.metadata, "document_id": chunk.document_id},
                    )
                )
        results.sort(key=lambda item: item.score, reverse=True)
        return results[:top_k]

    def clear(self) -> None:
        self.chunks.clear()
        self.doc_freq.clear()
        self.avgdl = 0.0


class DocumentStore:
    def __init__(self) -> None:
        self.index = BM25Index()
        self.documents: dict[str, Document] = {}

    def ingest(self, documents: list[Document], *, max_chars: int = 700) -> int:
        for document in documents:
            self.documents[document.id] = document
        self.index.clear()
        count = 0
        for document in self.documents.values():
            for index, chunk in enumerate(chunk_text(document.text, max_chars=max_chars)):
                chunk_id = f"{document.id}#{index}"
                self.index.add_chunk(chunk_id, document.id, chunk, document.metadata)
                count += 1
        return count

    def reset(self) -> None:
        self.index.clear()
        self.documents.clear()

    def search(self, query: str, *, top_k: int = 5, rerank: bool = True) -> list[RetrievedContext]:
        pool = max(top_k, 8) if rerank else top_k
        hits = self.index.search(query, top_k=pool)
        if not rerank:
            return hits[:top_k]
        terms = [token for token in tokenize(query) if len(token) > 2 and token not in _IGNORED_QUERY_TOKENS]
        if not terms:
            return hits[:top_k]

        def rank(hit: RetrievedContext) -> float:
            text = hit.text.lower()
            covered = sum(1 for term in terms if term in text)
            return hit.score + covered / len(terms)

        return sorted(hits, key=rank, reverse=True)[:top_k]
