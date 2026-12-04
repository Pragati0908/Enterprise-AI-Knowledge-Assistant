
from unittest.mock import MagicMock

from app.services.hybrid_retriever import HybridRetriever


def test_retrieve_fused_does_not_call_heuristic_rerank():

    dense = MagicMock()

    dense.retrieve.return_value = [
        {
            "vector_id": 1,
            "chunk_id": "1",
            "document": "INV-1001.docx",
            "source": "INV-1001.docx",
            "text": "Invoice unit price INR 1200",
        }
    ]

    metadata_store = MagicMock()

    hybrid = HybridRetriever(
        dense_retriever=dense,
        metadata_store=metadata_store,
    )

    hybrid.lexical_retriever = MagicMock()

    hybrid.lexical_retriever.retrieve.return_value = [
        {
            "vector_id": 2,
            "chunk_id": "1",
            "document": "PO-1001.docx",
            "source": "PO-1001.docx",
            "text": "Purchase order unit price INR 1000",
            "bm25_score": 2.0,
        }
    ]

    hybrid.rerank = MagicMock(
        side_effect=AssertionError(
            "Heuristic reranking must not run in pure RRF."
        )
    )

    result = hybrid.retrieve_fused_with_status(
        query="Compare invoice and purchase order unit prices",
        top_k=30,
        candidate_k=20,
    )

    assert len(result["results"]) == 2

    assert result["retrieval_status"] == "success"

    assert result["dense_status"] == "success"

    assert result["lexical_status"] == "success"

    assert all(
        "rrf_score" in item
        for item in result["results"]
    )

    assert all(
        "rerank_score" not in item
        for item in result["results"]
    )

    hybrid.rerank.assert_not_called()


def test_existing_retrieve_still_uses_heuristic_reranking():

    dense = MagicMock()

    dense.retrieve.return_value = [
        {
            "vector_id": 1,
            "chunk_id": "1",
            "document": "INV-1001.docx",
            "source": "INV-1001.docx",
            "text": "Invoice unit price INR 1200",
        }
    ]

    metadata_store = MagicMock()

    hybrid = HybridRetriever(
        dense_retriever=dense,
        metadata_store=metadata_store,
    )

    hybrid.lexical_retriever = MagicMock()

    hybrid.lexical_retriever.retrieve.return_value = []

    hybrid.rerank = MagicMock(
        side_effect=lambda query, candidates: candidates
    )

    result = hybrid.retrieve_with_status(
        query="Invoice unit price",
        top_k=5,
        candidate_k=20,
    )

    assert result["retrieval_status"] == "success"

    hybrid.rerank.assert_called_once()
