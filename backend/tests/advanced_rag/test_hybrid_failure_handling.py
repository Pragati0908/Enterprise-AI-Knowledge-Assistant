from unittest.mock import Mock

from app.services.hybrid_retriever import HybridRetriever


class FakeMetadataStore:

    def get_all(self):
        return []


def make_retriever(dense, lexical):

    retriever = HybridRetriever(
        dense_retriever=dense,
        metadata_store=FakeMetadataStore(),
    )

    retriever.lexical_retriever = lexical

    return retriever


def test_dense_failure_lexical_success():

    dense = Mock()

    dense.retrieve.side_effect = RuntimeError(
        "FAISS unavailable"
    )

    lexical = Mock()

    lexical.retrieve.return_value = [
        {
            "vector_id": 1,
            "document": "INV-1001.docx",
            "source": "INV-1001.docx",
            "chunk_id": "invoice-chunk",
            "page": 1,
            "text": "Invoice unit price is INR 1200.",
            "bm25_score": 1.2,
        }
    ]

    retriever = make_retriever(dense, lexical)

    result = retriever.retrieve_with_status(
        query="INR 1200",
        top_k=5,
        candidate_k=20,
    )

    assert result["dense_status"] == "fallback"
    assert result["lexical_status"] == "success"
    assert result["retrieval_status"] == "partial"

    assert len(result["results"]) == 1


def test_lexical_failure_dense_success():

    dense = Mock()

    dense.retrieve.return_value = [
        {
            "vector_id": 1,
            "document": "INV-1001.docx",
            "source": "INV-1001.docx",
            "chunk_id": "invoice-chunk",
            "page": 1,
            "text": "Invoice unit price is INR 1200.",
            "distance": 0.2,
        }
    ]

    lexical = Mock()

    lexical.retrieve.side_effect = RuntimeError(
        "BM25 unavailable"
    )

    retriever = make_retriever(dense, lexical)

    result = retriever.retrieve_with_status(
        query="invoice price",
        top_k=5,
        candidate_k=20,
    )

    assert result["dense_status"] == "success"
    assert result["lexical_status"] == "fallback"
    assert result["retrieval_status"] == "partial"

    assert len(result["results"]) == 1


def test_both_retrievers_fail():

    dense = Mock()

    dense.retrieve.side_effect = RuntimeError(
        "FAISS unavailable"
    )

    lexical = Mock()

    lexical.retrieve.side_effect = RuntimeError(
        "BM25 unavailable"
    )

    retriever = make_retriever(dense, lexical)

    result = retriever.retrieve_with_status(
        query="invoice price",
        top_k=5,
        candidate_k=20,
    )

    assert result["dense_status"] == "fallback"
    assert result["lexical_status"] == "fallback"
    assert result["retrieval_status"] == "fallback"

    assert result["results"] == []


def test_both_retrievers_return_empty():

    dense = Mock()
    dense.retrieve.return_value = []

    lexical = Mock()
    lexical.retrieve.return_value = []

    retriever = make_retriever(dense, lexical)

    result = retriever.retrieve_with_status(
        query="unknown term",
        top_k=5,
        candidate_k=20,
    )

    assert result["dense_status"] == "empty"
    assert result["lexical_status"] == "empty"
    assert result["retrieval_status"] == "empty"

    assert result["results"] == []


def test_duplicate_passage_is_fused_once():

    candidate = {
        "vector_id": 7,
        "document": "INV-1001.docx",
        "source": "INV-1001.docx",
        "chunk_id": "invoice-chunk",
        "page": 1,
        "text": "Invoice unit price is INR 1200.",
    }

    dense = Mock()
    dense.retrieve.return_value = [dict(candidate)]

    lexical = Mock()
    lexical.retrieve.return_value = [
        {
            **candidate,
            "bm25_score": 1.5,
        }
    ]

    retriever = make_retriever(dense, lexical)

    result = retriever.retrieve_with_status(
        query="INR 1200",
        top_k=5,
        candidate_k=20,
    )

    assert len(result["results"]) == 1

    item = result["results"][0]

    assert item["vector_id"] == 7

    assert set(item["retrieval_methods"]) == {
        "dense",
        "lexical",
    }


def test_candidate_without_vector_id_can_use_chunk_identity():

    dense = Mock()

    dense.retrieve.return_value = [
        {
            "document": "INV-1001.docx",
            "chunk_id": "invoice-chunk",
            "text": "Invoice unit price is INR 1200.",
        }
    ]

    lexical = Mock()

    lexical.retrieve.return_value = [
        {
            "document": "INV-1001.docx",
            "chunk_id": "invoice-chunk",
            "text": "Invoice unit price is INR 1200.",
            "bm25_score": 1.5,
        }
    ]

    retriever = make_retriever(dense, lexical)

    result = retriever.retrieve_with_status(
        query="INR 1200",
        top_k=5,
        candidate_k=20,
    )

    assert len(result["results"]) == 1
    assert result["results"][0]["chunk_id"] == "invoice-chunk"