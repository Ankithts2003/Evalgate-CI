from __future__ import annotations

from pathlib import Path

import yaml

from evalgate_demo.retrieval import Document


def corpus_path() -> Path:
    return Path(__file__).parent / "data" / "corpus.yaml"


def load_seed_documents(path: str | Path | None = None) -> list[Document]:
    target = Path(path) if path else corpus_path()
    payload = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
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
