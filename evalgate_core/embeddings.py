"""Optional sentence-embedding cosine similarity.

Disabled unless EVALGATE_EMBEDDINGS is true. Token overlap is never returned
from this module, so a missing model cannot be reported as semantic similarity.
"""

from __future__ import annotations

import os
from typing import Any

_MISSING = object()
_model: Any = _MISSING


def embeddings_enabled() -> bool:
    return os.environ.get("EVALGATE_EMBEDDINGS", "").strip().lower() in {"1", "true", "yes", "on"}


def embedding_cosine(left: str, right: str) -> float | None:
    if not embeddings_enabled():
        return None
    if not left.strip() or not right.strip():
        return 0.0
    model = _load_model()
    if model is None:
        return None
    vectors = model.encode([left, right], normalize_embeddings=True)
    return float(max(0.0, min(1.0, vectors[0] @ vectors[1])))


def _load_model() -> Any:
    global _model
    if _model is _MISSING:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            _model = None
        else:
            name = os.environ.get(
                "EVALGATE_EMBEDDING_MODEL",
                "sentence-transformers/all-MiniLM-L6-v2",
            )
            _model = SentenceTransformer(name)
    return _model
