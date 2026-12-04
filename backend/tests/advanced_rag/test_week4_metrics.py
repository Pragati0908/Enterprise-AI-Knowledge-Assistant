
import pytest

from app.services.advanced_rag.evaluation_metrics import (
    make_passage_id,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    mean_reciprocal_rank,
    dcg_at_k,
    ndcg_at_k,
    graded_context_relevance_at_k,
    source_accuracy_at_k,
    evaluate_query,
)


# =========================================================
# 1. PASSAGE IDENTITY TESTS
# =========================================================

def test_same_chunk_id_in_different_documents_is_unique():

    po_passage = make_passage_id(
        "PO-1001.docx",
        "1",
    )

    invoice_passage = make_passage_id(
        "INV-1001.docx",
        "1",
    )

    assert po_passage != invoice_passage


def test_passage_identity_normalizes_source_path():

    first = make_passage_id(
        r"PO-1001.docx",
        1,
    )

    second = make_passage_id(
        "PO-1001.docx",
        "1",
    )

    assert first == second


def test_passage_identity_rejects_missing_source():

    with pytest.raises(ValueError):
        make_passage_id("", "1")


def test_passage_identity_rejects_missing_chunk_id():

    with pytest.raises(ValueError):
        make_passage_id("PO-1001.docx", None)


# =========================================================
# 2. PRECISION@K TESTS
# =========================================================

def test_precision_at_5():

    retrieved = ["A", "X", "B", "Y", "Z"]

    relevant = {"A", "B", "C"}

    assert precision_at_k(
        retrieved,
        relevant,
        5,
    ) == pytest.approx(0.4)


def test_precision_when_no_relevant_passage():

    assert precision_at_k(
        ["X", "Y"],
        set(),
        5,
    ) == 0.0


def test_precision_when_no_results():

    assert precision_at_k(
        [],
        {"A"},
        5,
    ) == 0.0


def test_precision_uses_k_as_denominator():

    assert precision_at_k(
        ["A", "B"],
        {"A", "B"},
        5,
    ) == pytest.approx(0.4)


# =========================================================
# 3. RECALL@K TESTS
# =========================================================

def test_recall_at_5():

    retrieved = ["A", "X", "B", "Y", "Z"]

    relevant = {"A", "B", "C"}

    assert recall_at_k(
        retrieved,
        relevant,
        5,
    ) == pytest.approx(2 / 3)


def test_recall_when_no_relevant_passage():

    assert recall_at_k(
        ["A", "B"],
        set(),
        5,
    ) == 0.0


def test_recall_when_no_results():

    assert recall_at_k(
        [],
        {"A", "B"},
        5,
    ) == 0.0


# =========================================================
# 4. MRR TESTS
# =========================================================

def test_reciprocal_rank():

    retrieved = ["X", "Y", "B", "A"]

    relevant = {"A", "B"}

    assert reciprocal_rank(
        retrieved,
        relevant,
    ) == pytest.approx(1 / 3)


def test_reciprocal_rank_when_no_relevant_passage():

    assert reciprocal_rank(
        ["X", "Y"],
        {"A"},
    ) == 0.0


def test_reciprocal_rank_first_result_relevant():

    assert reciprocal_rank(
        ["A", "X", "Y"],
        {"A", "B"},
    ) == 1.0


def test_mean_reciprocal_rank():

    query_results = [
        ["A", "X", "Y"],
        ["X", "B", "Y"],
        ["X", "Y", "Z"],
    ]

    query_relevants = [
        {"A"},
        {"B"},
        {"C"},
    ]

    expected = (
        1.0 + (1 / 2) + 0.0
    ) / 3

    assert mean_reciprocal_rank(
        query_results,
        query_relevants,
    ) == pytest.approx(expected)


def test_mrr_rejects_different_query_counts():

    with pytest.raises(ValueError):

        mean_reciprocal_rank(
            [["A"]],
            [{"A"}, {"B"}],
        )


# =========================================================
# 5. DCG AND NDCG TESTS
# =========================================================

def test_dcg_at_5():

    retrieved = ["A", "B", "X"]

    grades = {
        "A": 3,
        "B": 2,
        "X": 0,
    }

    expected = (
        7 / 1.0
        + 3 / 1.584962500721156
    )

    assert dcg_at_k(
        retrieved,
        grades,
        5,
    ) == pytest.approx(expected)


def test_ndcg_perfect_ranking():

    retrieved = ["A", "B", "C"]

    grades = {
        "A": 3,
        "B": 2,
        "C": 1,
    }

    assert ndcg_at_k(
        retrieved,
        grades,
        5,
    ) == pytest.approx(1.0)


def test_ndcg_imperfect_ranking():

    retrieved = ["C", "B", "A"]

    grades = {
        "A": 3,
        "B": 2,
        "C": 1,
    }

    result = ndcg_at_k(
        retrieved,
        grades,
        5,
    )

    assert 0.0 < result < 1.0


def test_ndcg_when_no_relevant_grades():

    retrieved = ["A", "B"]

    grades = {
        "A": 0,
        "B": 0,
    }

    assert ndcg_at_k(
        retrieved,
        grades,
        5,
    ) == 0.0


# =========================================================
# 6. GRADED CONTEXT RELEVANCE TESTS
# =========================================================

def test_graded_context_relevance_at_5():

    retrieved = ["A", "B", "X", "C", "Y"]

    grades = {
        "A": 3,
        "B": 2,
        "C": 1,
    }

    assert graded_context_relevance_at_k(
        retrieved,
        grades,
        5,
    ) == pytest.approx(6 / 15)


def test_graded_context_missing_passages_receive_zero():

    retrieved = ["A", "X"]

    grades = {
        "A": 3,
    }

    assert graded_context_relevance_at_k(
        retrieved,
        grades,
        5,
    ) == pytest.approx(3 / 15)


def test_graded_context_rejects_invalid_grade():

    with pytest.raises(ValueError):

        graded_context_relevance_at_k(
            ["A"],
            {"A": 4},
            5,
        )


# =========================================================
# 7. SOURCE ACCURACY TESTS
# =========================================================

def test_source_accuracy_at_5():

    retrieved_results = [
        {"source": "INV-1001.docx"},
        {"source": "PO-1001.docx"},
        {"source": "CP-1001.docx"},
        {"source": "CT-1001.docx"},
        {"source": "INV-1001.docx"},
    ]

    expected_documents = {
        "INV-1001",
        "PO-1001",
    }

    assert source_accuracy_at_k(
        retrieved_results,
        expected_documents,
        5,
    ) == pytest.approx(3 / 5)


def test_source_accuracy_accepts_filename_or_document_id():

    retrieved_results = [
        {"source": "PO-1001.docx"},
    ]

    expected_documents = {"PO-1001"}

    assert source_accuracy_at_k(
        retrieved_results,
        expected_documents,
        5,
    ) == pytest.approx(1.0)


def test_missing_source_is_not_counted_as_correct():

    retrieved_results = [
        {"source": "INV-1001.docx"},
        {"source": None},
        {},
    ]

    expected_documents = {"INV-1001"}

    assert source_accuracy_at_k(
        retrieved_results,
        expected_documents,
        5,
    ) == pytest.approx(1 / 3)


def test_source_accuracy_when_no_results():

    assert source_accuracy_at_k(
        [],
        {"PO-1001"},
        5,
    ) == 0.0


# =========================================================
# 8. INVALID INPUT TESTS
# =========================================================

@pytest.mark.parametrize(
    "invalid_k",
    [0, -1, 1.5, True, "5"],
)
def test_metrics_reject_invalid_k(invalid_k):

    with pytest.raises(ValueError):
        precision_at_k(
            ["A"],
            {"A"},
            invalid_k,
        )


# =========================================================
# 9. INTEGRATED QUERY EVALUATION TEST
# =========================================================

def test_evaluate_query_calculates_all_metrics():

    retrieved_results = [
        {
            "source": "INV-1001.docx",
            "chunk_id": "1",
        },
        {
            "source": "PO-1001.docx",
            "chunk_id": "1",
        },
        {
            "source": "CT-1001.docx",
            "chunk_id": "1",
        },
        {
            "source": "CP-1001.docx",
            "chunk_id": "1",
        },
        {
            "source": "OTHER.docx",
            "chunk_id": "1",
        },
    ]

    invoice_id = make_passage_id(
        "INV-1001.docx",
        "1",
    )

    po_id = make_passage_id(
        "PO-1001.docx",
        "1",
    )

    contract_id = make_passage_id(
        "CT-1001.docx",
        "1",
    )

    compliance_id = make_passage_id(
        "CP-1001.docx",
        "1",
    )

    relevant_passages = {
        invoice_id,
        po_id,
    }

    relevance_grades = {
        invoice_id: 3,
        po_id: 3,
        contract_id: 0,
        compliance_id: 0,
    }

    expected_documents = {
        "INV-1001",
        "PO-1001",
    }

    result = evaluate_query(
        retrieved_results=retrieved_results,
        relevant_passages=relevant_passages,
        relevance_grades=relevance_grades,
        expected_documents=expected_documents,
        k=5,
    )

    assert result["precision_at_k"] == pytest.approx(2 / 5)

    assert result["recall_at_k"] == pytest.approx(1.0)

    assert result["reciprocal_rank"] == pytest.approx(1.0)

    assert 0.0 <= result["ndcg_at_k"] <= 1.0

    assert result["graded_context_relevance_at_k"] == pytest.approx(
        6 / 15
    )

    assert result["source_accuracy_at_k"] == pytest.approx(2 / 5)
