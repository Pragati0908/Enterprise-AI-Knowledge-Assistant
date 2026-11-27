from unittest.mock import Mock

import pytest

from app.services.advanced_rag.reranking_service import (
    RerankingService,
)


def sample_candidates():
    return [
        {
            "vector_id": 1,
            "document": "contract.docx",
            "source": "contract.docx",
            "chunk_id": "chunk-contract",
            "page": 1,
            "text": "Vendor payment terms are 30 days.",
        },
        {
            "vector_id": 2,
            "document": "invoice.docx",
            "source": "invoice.docx",
            "chunk_id": "chunk-invoice",
            "page": 1,
            "text": "Invoice unit price is INR 1200.",
        },
        {
            "vector_id": 3,
            "document": "purchase_order.docx",
            "source": "purchase_order.docx",
            "chunk_id": "chunk-po",
            "page": 1,
            "text": "Purchase order unit price is INR 1000.",
        },
    ]


def test_reranking_orders_by_score():

    model = Mock()

    model.predict.return_value = [
        0.10,
        0.95,
        0.90,
    ]

    service = RerankingService(
        model=model
    )

    results, status = service.rerank_with_status(
        query="Compare invoice and PO unit prices.",
        candidates=sample_candidates(),
        top_k=3,
    )

    assert status == "success"

    assert results[0]["chunk_id"] == "chunk-invoice"
    assert results[1]["chunk_id"] == "chunk-po"

    assert results[0]["rerank_score"] == pytest.approx(0.95)


def test_reranking_preserves_original_metadata():

    model = Mock()

    model.predict.return_value = [
        0.9,
        0.8,
        0.7,
    ]

    service = RerankingService(model=model)

    original = sample_candidates()

    results, status = service.rerank_with_status(
        query="Compare prices.",
        candidates=original,
        top_k=3,
    )

    assert status == "success"

    assert results[0]["vector_id"] == 1
    assert results[0]["chunk_id"] == "chunk-contract"
    assert results[0]["document"] == "contract.docx"
    assert results[0]["source"] == "contract.docx"
    assert results[0]["page"] == 1

    assert "rerank_score" not in original[0]


def test_candidate_limit_is_respected():

    model = Mock()

    model.predict.return_value = [0.5] * 30

    service = RerankingService(
        model=model,
        max_candidates=30,
    )

    candidates = [
        {
            "vector_id": index,
            "chunk_id": f"chunk-{index}",
            "text": f"Evidence passage {index}.",
        }
        for index in range(40)
    ]

    results, status = service.rerank_with_status(
        query="Find relevant evidence.",
        candidates=candidates,
        top_k=5,
    )

    assert status == "success"
    assert len(results) == 5

    assert model.predict.call_count == 1

    pairs = model.predict.call_args.args[0]

    assert len(pairs) == 30


def test_model_failure_uses_original_hybrid_ranking():

    model = Mock()

    model.predict.side_effect = RuntimeError(
        "Simulated inference failure."
    )

    service = RerankingService(model=model)

    original = sample_candidates()

    results, status = service.rerank_with_status(
        query="Compare prices.",
        candidates=original,
        top_k=3,
    )

    assert status == "fallback"

    assert [
        item["chunk_id"] for item in results
    ] == [
        item["chunk_id"] for item in original
    ]

    assert all(
        "rerank_score" not in item
        for item in results
    )


def test_model_score_count_mismatch_uses_fallback():

    model = Mock()

    model.predict.return_value = [0.9]

    service = RerankingService(model=model)

    original = sample_candidates()

    results, status = service.rerank_with_status(
        query="Compare prices.",
        candidates=original,
        top_k=3,
    )

    assert status == "fallback"

    assert len(results) == 3

    assert results[0]["chunk_id"] == "chunk-contract"


def test_invalid_candidate_text_uses_fallback():

    model = Mock()

    service = RerankingService(model=model)

    candidates = sample_candidates()

    candidates[1]["text"] = ""

    results, status = service.rerank_with_status(
        query="Compare prices.",
        candidates=candidates,
        top_k=3,
    )

    assert status == "fallback"

    assert results[0]["chunk_id"] == "chunk-contract"

    model.predict.assert_not_called()


def test_disabled_reranking():

    service = RerankingService(
        enabled=False
    )

    results, status = service.rerank_with_status(
        query="Compare prices.",
        candidates=sample_candidates(),
        top_k=2,
    )

    assert status == "disabled"
    assert len(results) == 2


def test_empty_candidates():

    service = RerankingService()

    results, status = service.rerank_with_status(
        query="Compare prices.",
        candidates=[],
        top_k=5,
    )

    assert results == []
    assert status == "not_run"


def test_empty_query_does_not_load_model():
    model = Mock()
    service = RerankingService(model=model)

    results, status = service.rerank_with_status(
        query="",
        candidates=sample_candidates(),
        top_k=3,
    )

    assert status == "not_run"
    assert len(results) == 3
    model.predict.assert_not_called()