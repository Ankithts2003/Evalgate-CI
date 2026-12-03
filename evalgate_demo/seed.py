from __future__ import annotations

from pathlib import Path

import yaml

from evalgate_demo.retrieval import Document


def load_seed_documents(path: str | Path | None = None) -> list[Document]:
    corpus_path = Path(path) if path else Path(__file__).parent / "data" / "corpus.yaml"
    payload = yaml.safe_load(corpus_path.read_text(encoding="utf-8")) or {}
    documents: list[Document] = []
    for item in payload.get("documents", []):
        documents.append(
            Document(
                id=str(item["id"]),
                text=str(item["text"]),
                metadata=dict(item.get("metadata", {})),
            )
        )
    return documents
