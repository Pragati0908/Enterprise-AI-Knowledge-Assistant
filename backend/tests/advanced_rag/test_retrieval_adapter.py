
from app.services.advanced_rag.retrieval_adapter import (
    SemanticRetrievalAdapter
)


def fake_search_function(query, top_k=10):

    results = [
        {
            "chunk_id": "chunk_001",
            "text": "Invoice details",
            "page": 1
        },
        {
            "chunk_id": "chunk_002",
            "text": "Purchase order details",
            "page": 2
        }
    ]

    return results[:top_k]


def test_adapter_returns_existing_results():

    adapter = SemanticRetrievalAdapter(
        search_function=fake_search_function
    )

    results = adapter.search(
        query="Find invoice INV-1001",
        top_k=5
    )

    assert len(results) == 2

    assert results[0]["chunk_id"] == "chunk_001"

    assert results[1]["chunk_id"] == "chunk_002"


def test_adapter_returns_empty_for_blank_query():

    adapter = SemanticRetrievalAdapter(
        search_function=fake_search_function
    )

    results = adapter.search(
        query="   ",
        top_k=5
    )

    assert results == []


def test_adapter_returns_empty_for_invalid_top_k():

    adapter = SemanticRetrievalAdapter(
        search_function=fake_search_function
    )

    results = adapter.search(
        query="Invoice details",
        top_k=0
    )

    assert results == []


def test_adapter_passes_query_and_top_k():

    captured = {}

    def mock_search(query, top_k=10):

        captured["query"] = query
        captured["top_k"] = top_k

        return []

    adapter = SemanticRetrievalAdapter(
        search_function=mock_search
    )

    adapter.search(
        query="Purchase order",
        top_k=3
    )

    assert captured["query"] == "Purchase order"
    assert captured["top_k"] == 3


def test_adapter_rejects_non_list_results():

    def invalid_search(query, top_k=10):
        return {"chunk_id": "chunk_001"}

    adapter = SemanticRetrievalAdapter(
        search_function=invalid_search
    )

    try:
        adapter.search(
            query="Invoice",
            top_k=5
        )
    except TypeError:
        pass
    else:
        raise AssertionError(
            "Adapter should reject non-list results."
        )
