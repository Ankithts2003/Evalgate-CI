from evalgate_demo.retrieval import Document, DocumentStore


def test_bm25_returns_relevant_chunk() -> None:
    store = DocumentStore()
    store.ingest(
        [
            Document(
                id="pto",
                text="Paid time off requests require manager approval at least ten business days in advance.",
                metadata={"title": "PTO"},
            ),
            Document(id="security", text="Security incidents must be reported within one hour.", metadata={}),
        ]
    )

    results = store.search("How much advance notice is required for paid time off?", top_k=2)

    assert results
    assert results[0].source_id == "pto"
    assert "ten business days" in results[0].text
