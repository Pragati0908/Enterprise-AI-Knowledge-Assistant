
import pytest

from app.services.advanced_rag.retrieval_metrics import (
    RetrievalMetrics
)


def test_recall_at_5():

    results = [
        {"chunk_id": "chunk_001"},
        {"chunk_id": "chunk_002"},
        {"chunk_id": "chunk_003"},
        {"chunk_id": "chunk_004"},
        {"chunk_id": "chunk_005"}
    ]

    expected = [
        "chunk_001",
        "chunk_005"
    ]

    score = RetrievalMetrics.recall_at_k(
        results,
        expected,
        k=5
    )

    assert score == 1.0


def test_precision_at_5():

    results = [
        {"chunk_id": "chunk_001"},
        {"chunk_id": "chunk_002"},
        {"chunk_id": "chunk_003"},
        {"chunk_id": "chunk_004"},
        {"chunk_id": "chunk_005"}
    ]

    expected = [
        "chunk_001",
        "chunk_005"
    ]

    score = RetrievalMetrics.precision_at_k(
        results,
        expected,
        k=5
    )

    assert score == 0.4


def test_mrr():

    results = [
        {"chunk_id": "chunk_001"},
        {"chunk_id": "chunk_002"},
        {"chunk_id": "chunk_003"}
    ]

    expected = [
        "chunk_003"
    ]

    score = RetrievalMetrics.mrr(
        results,
        expected
    )

    assert score == pytest.approx(1 / 3)


def test_mrr_when_relevant_chunk_is_first():

    results = [
        {"chunk_id": "chunk_001"},
        {"chunk_id": "chunk_002"}
    ]

    expected = ["chunk_001"]

    score = RetrievalMetrics.mrr(
        results,
        expected
    )

    assert score == 1.0


def test_metrics_return_zero_when_no_relevant_results():

    results = [
        {"chunk_id": "chunk_001"},
        {"chunk_id": "chunk_002"}
    ]

    expected = ["chunk_999"]

    assert RetrievalMetrics.precision_at_k(
        results, expected, k=5
    ) == 0.0

    assert RetrievalMetrics.recall_at_k(
        results, expected, k=5
    ) == 0.0

    assert RetrievalMetrics.mrr(
        results, expected
    ) == 0.0


def test_empty_expected_chunks():

    results = [
        {"chunk_id": "chunk_001"}
    ]

    assert RetrievalMetrics.precision_at_k(
        results, [], k=5
    ) == 0.0

    assert RetrievalMetrics.recall_at_k(
        results, [], k=5
    ) == 0.0

    assert RetrievalMetrics.mrr(
        results, []
    ) == 0.0


def test_invalid_k():

    results = [
        {"chunk_id": "chunk_001"}
    ]

    with pytest.raises(ValueError):
        RetrievalMetrics.precision_at_k(
            results, ["chunk_001"], k=0
        )

    with pytest.raises(ValueError):
        RetrievalMetrics.recall_at_k(
            results, ["chunk_001"], k=0
        )


def test_missing_chunk_id():

    results = [
        {"document": "PO-1001.docx"}
    ]

    with pytest.raises(ValueError):
        RetrievalMetrics.recall_at_k(
            results, ["chunk_001"], k=5
        )
