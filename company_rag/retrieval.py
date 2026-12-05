from __future__ import annotations

from typing import Any

from evalgate_core.schemas import RetrievedContext
from evalgate_demo.retrieval import Document, DocumentStore, tokenize


class CompanyDocumentStore:
    """BM25 store with department / title boosting for a noisier company KB."""

    def __init__(self) -> None:
        self._store = DocumentStore()

    @property
    def documents(self) -> dict[str, Document]:
        return self._store.documents

    def reset(self) -> None:
        self._store.reset()

    def ingest(self, documents: list[Document], *, max_chars: int = 900) -> int:
        return self._store.ingest(documents, max_chars=max_chars)

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        department: str | None = None,
        rerank: bool = True,
    ) -> list[RetrievedContext]:
        # Over-fetch so department boosts can reshuffle results.
        pool = self._store.search(query, top_k=max(top_k * 4, 12), rerank=rerank)
        query_tokens = set(tokenize(query))
        scored: list[tuple[float, RetrievedContext]] = []
        for context in pool:
            meta = self._chunk_metadata(context)
            score = float(context.score or 0.0)
            dept = str(meta.get("department") or meta.get("owner") or "").lower()
            title = str(meta.get("title") or "").lower()
            if department and dept and department.lower() not in dept:
                score *= 0.35
            title_tokens = set(tokenize(title))
            score += 0.15 * len(query_tokens & title_tokens)
            if meta.get("status") == "draft":
                score *= 0.2
            if meta.get("status") == "deprecated":
                score *= 0.1
            scored.append((score, context.model_copy(update={"score": score})))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [context for _, context in scored[:top_k]]

    def _chunk_metadata(self, context: RetrievedContext) -> dict[str, Any]:
        document_id = context.source_id or context.id.split("#", 1)[0]
        document = self._store.documents.get(document_id)
        return dict(document.metadata) if document else {}
