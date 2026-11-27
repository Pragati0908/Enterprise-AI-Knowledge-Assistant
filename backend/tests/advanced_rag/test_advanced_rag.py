from unittest.mock import Mock

from app.services.advanced_rag.advanced_rag_service import (
    AdvancedRAGService,
)


def sample_retrieval():

    return {
        "results": [
            {
                "vector_id": 10,
                "document": "INV-1001.docx",
                "source": "INV-1001.docx",
                "chunk_id": "invoice-chunk",
                "page": 1,
                "text": "Invoice unit price is INR 1200.",
                "rrf_score": 0.03,
                "retrieval_methods": ["dense", "lexical"],
            },
            {
                "vector_id": 20,
                "document": "PO-1001.docx",
                "source": "PO-1001.docx",
                "chunk_id": "po-chunk",
                "page": 1,
                "text": "Purchase order unit price is INR 1000.",
                "rrf_score": 0.02,
                "retrieval_methods": ["dense", "lexical"],
            },
        ],
        "dense_status": "success",
        "lexical_status": "success",
        "retrieval_status": "success",
    }


def test_advanced_rag_retrieval():

    hybrid = Mock()

    hybrid.retrieve_with_status.return_value = (
        sample_retrieval()
    )

    reranker = Mock()

    reranker.rerank_with_status.return_value = (
        sample_retrieval()["results"],
        "success",
    )

    service = AdvancedRAGService(
        hybrid_retriever=hybrid,
        reranker=reranker,
    )

    result = service.retrieve(
        query="Compare invoice and PO unit prices.",
        candidate_k=20,
        final_k=5,
    )

    assert len(result["results"]) == 2

    assert result["retrieval_status"] == "success"
    assert result["dense_status"] == "success"
    assert result["lexical_status"] == "success"
    assert result["reranking_status"] == "success"

    hybrid.retrieve_with_status.assert_called_once()

    reranker.rerank_with_status.assert_called_once()


def test_empty_query_does_not_call_retrievers():

    hybrid = Mock()
    reranker = Mock()

    service = AdvancedRAGService(
        hybrid_retriever=hybrid,
        reranker=reranker,
    )

    result = service.retrieve(
        query="   "
    )

    assert result["results"] == []
    assert result["retrieval_status"] == "empty_query"

    hybrid.retrieve_with_status.assert_not_called()
    reranker.rerank_with_status.assert_not_called()


def test_empty_retrieval_skips_reranking():

    hybrid = Mock()

    hybrid.retrieve_with_status.return_value = {
        "results": [],
        "dense_status": "empty",
        "lexical_status": "empty",
        "retrieval_status": "empty",
    }

    reranker = Mock()

    service = AdvancedRAGService(
        hybrid_retriever=hybrid,
        reranker=reranker,
    )

    result = service.retrieve(
        query="Find the invoice price."
    )

    assert result["results"] == []
    assert result["reranking_status"] == "not_run"

    reranker.rerank_with_status.assert_not_called()


def test_reranking_failure_preserves_hybrid_results():

    hybrid_results = sample_retrieval()

    hybrid = Mock()
    hybrid.retrieve_with_status.return_value = hybrid_results

    reranker = Mock()
    reranker.rerank_with_status.side_effect = RuntimeError(
        "Simulated reranking failure."
    )

    service = AdvancedRAGService(
        hybrid_retriever=hybrid,
        reranker=reranker,
    )

    result = service.retrieve(
        query="Compare invoice and PO prices."
    )

    assert result["reranking_status"] == "fallback"

    assert [
        item["chunk_id"]
        for item in result["results"]
    ] == [
        item["chunk_id"]
        for item in hybrid_results["results"]
    ]


def test_partial_retrieval_status_is_preserved():

    hybrid_results = sample_retrieval()

    hybrid_results["dense_status"] = "fallback"
    hybrid_results["lexical_status"] = "success"
    hybrid_results["retrieval_status"] = "partial"

    hybrid = Mock()
    hybrid.retrieve_with_status.return_value = hybrid_results

    reranker = Mock()
    reranker.rerank_with_status.return_value = (
        hybrid_results["results"],
        "success",
    )

    service = AdvancedRAGService(
        hybrid_retriever=hybrid,
        reranker=reranker,
    )

    result = service.retrieve(
        query="Find invoice price."
    )

    assert result["dense_status"] == "fallback"
    assert result["lexical_status"] == "success"
    assert result["retrieval_status"] == "partial"
    assert result["reranking_status"] == "success"