
from app.services.hybrid_retriever import HybridRetriever


class FakeMetadataStore:

    def __init__(self):

        self.records = [
            {
                "vector_id": 0,
                "document": "PO-1001.docx",
                "source": "PO-1001.docx",
                "page": 1,
                "chunk_id": 1,
                "text": "PO Number PO-1001 Quantity 100 units Unit Price INR 1000",
                "start_index": 0,
                "end_index": 58,
                "chunk_length": 58,
            },
            {
                "vector_id": 1,
                "document": "INV-1001.docx",
                "source": "INV-1001.docx",
                "page": 1,
                "chunk_id": 1,
                "text": "Invoice Number INV-1001 Unit Price INR 1200 Total Amount INR 120000",
                "start_index": 0,
                "end_index": 68,
                "chunk_length": 68,
            },
            {
                "vector_id": 2,
                "document": "CT-1001.docx",
                "source": "CT-1001.docx",
                "page": 1,
                "chunk_id": 1,
                "text": "Contract Payment Terms 30 days Renewal Date 31 December 2026",
                "start_index": 0,
                "end_index": 61,
                "chunk_length": 61,
            },
        ]

    def get_all(self):
        return self.records


class FakeDenseRetriever:

    def retrieve(self, query, top_k=5):

        return [
            {
                "vector_id": 2,
                "document": "CT-1001.docx",
                "source": "CT-1001.docx",
                "page": 1,
                "chunk_id": 1,
                "text": "Contract Payment Terms 30 days Renewal Date 31 December 2026",
                "distance": 0.25,
            }
        ][:top_k]


def test_bm25_retrieves_exact_document_identifier():

    retriever = HybridRetriever(
        dense_retriever=FakeDenseRetriever(),
        metadata_store=FakeMetadataStore(),
    )

    results = retriever.lexical_retriever.retrieve(
        query="PO-1001",
        top_k=3,
    )

    assert results
    assert results[0]["document"] == "PO-1001.docx"


def test_hybrid_retrieval_combines_dense_and_lexical():

    retriever = HybridRetriever(
        dense_retriever=FakeDenseRetriever(),
        metadata_store=FakeMetadataStore(),
    )

    results = retriever.retrieve(
        query="Payment Terms 30 days",
        top_k=3,
    )

    assert results

    vector_ids = {
        result["vector_id"]
        for result in results
    }

    assert 2 in vector_ids

    assert all(
        "rrf_score" in result
        for result in results
    )


def test_hybrid_results_preserve_citation_metadata():

    retriever = HybridRetriever(
        dense_retriever=FakeDenseRetriever(),
        metadata_store=FakeMetadataStore(),
    )

    results = retriever.retrieve(
        query="Invoice Number INV-1001",
        top_k=3,
    )

    assert results

    for result in results:
        assert "vector_id" in result
        assert "document" in result
        assert "source" in result
        assert "page" in result
        assert "text" in result


def test_empty_query_returns_empty_results():

    retriever = HybridRetriever(
        dense_retriever=FakeDenseRetriever(),
        metadata_store=FakeMetadataStore(),
    )

    assert retriever.retrieve("   ") == []


def test_invalid_top_k_is_rejected():

    retriever = HybridRetriever(
        dense_retriever=FakeDenseRetriever(),
        metadata_store=FakeMetadataStore(),
    )

    try:
        retriever.retrieve("PO-1001", top_k=0)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError")
